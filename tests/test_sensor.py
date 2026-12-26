"""Tests for the sensor platform."""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Callable

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.idokep.api import IdokepApiClientCommunicationError, Page

from .helpers import entity_id


async def test_sensors(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    setup_integration: Callable,
) -> None:
    """Sensors expose the parsed values with proper device classes."""
    await setup_integration()

    temperature = hass.states.get(entity_id(hass, "sensor", "temperature"))
    assert temperature.state == "7"
    assert temperature.attributes["unit_of_measurement"] == "°C"
    assert temperature.attributes["device_class"] == "temperature"
    assert temperature.attributes["state_class"] == "measurement"

    condition = hass.states.get(entity_id(hass, "sensor", "condition"))
    assert condition.state == "cloudy"
    assert "sunny" in condition.attributes["options"]

    sunrise = hass.states.get(entity_id(hass, "sensor", "sunrise"))
    assert sunrise.state == "2026-12-18T06:27:00+00:00"
    assert hass.states.get(entity_id(hass, "sensor", "sunset")).state == (
        "2026-12-18T14:53:00+00:00"
    )
    assert hass.states.get(entity_id(hass, "sensor", "short_forecast")).state == (
        "Melegfronti tünetek jelentkezhetnek"
    )

    condition_hu = entity_id(hass, "sensor", "condition_hu")
    assert entity_registry.async_get(condition_hu).disabled_by is not None
    assert hass.states.get(condition_hu) is None


async def test_sensors_unavailable_when_update_fails(
    hass: HomeAssistant,
    setup_integration: Callable,
    pages: dict,
) -> None:
    """Entities become unavailable when the site cannot be reached."""
    entry = await setup_integration()
    pages[Page.CURRENT] = IdokepApiClientCommunicationError("down")
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(entity_id(hass, "sensor", "temperature"))
    assert state.state == STATE_UNAVAILABLE


async def test_phenomena(
    hass: HomeAssistant,
    setup_integration: Callable,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Daily phenomena follow the calendar day and the current page."""
    entry = await setup_integration()
    today = entity_id(hass, "sensor", "phenomenon_today")
    tomorrow = entity_id(hass, "sensor", "phenomenon_tomorrow")
    upcoming = entity_id(hass, "sensor", "next_phenomenon")

    assert hass.states.get(today).state == "Köd"
    assert hass.states.get(today).attributes["phenomena"] == [
        {"date": "2026-12-18", "type": "fog", "description": "Köd"}
    ]
    assert hass.states.get(tomorrow).attributes["phenomena"][0]["type"] == "wind"
    assert hass.states.get(upcoming).state == "Köd"
    assert hass.states.get(upcoming).attributes["date"] == "2026-12-18"
    assert len(hass.states.get(upcoming).attributes["phenomena"]) == 5

    # 23:30 UTC on the 22nd is already the 23rd in Hungary.
    freezer.move_to("2026-12-22T23:30:00+00:00")
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(today).state == "none"
    assert hass.states.get(upcoming).state == "none"
    assert hass.states.get(upcoming).attributes["date"] is None

    pages[Page.CURRENT] = (
        "<title>Budapest időjárás</title><div class='current-temperature'>1 °C</div>"
    )
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(today).state == STATE_UNAVAILABLE
    assert hass.states.get(upcoming).state == STATE_UNAVAILABLE


def _without_first_column(html: str) -> str:
    """Return the page as Időkép serves it in the evening."""
    marker = '<div class="ik dailyForecastCol">'
    before, _today, rest = html.split(marker, 2)
    return before + marker + rest


async def test_phenomena_without_todays_column(
    hass: HomeAssistant, setup_integration: Callable, pages: dict
) -> None:
    """Today's phenomena survive the evening page."""
    entry = await setup_integration()
    pages[Page.CURRENT] = _without_first_column(pages[Page.CURRENT])
    for _ in range(2):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        today = hass.states.get(entity_id(hass, "sensor", "phenomenon_today"))
        assert today.state == "Köd"
        assert today.attributes["phenomena"][0]["type"] == "fog"
        upcoming = hass.states.get(entity_id(hass, "sensor", "next_phenomenon"))
        assert upcoming.attributes["date"] == "2026-12-18"


async def test_phenomena_unknown_after_evening_start(
    hass: HomeAssistant, setup_integration: Callable, pages: dict
) -> None:
    """Without an earlier page today is unknown, not free of phenomena."""
    pages[Page.CURRENT] = _without_first_column(pages[Page.CURRENT])
    await setup_integration()
    today = hass.states.get(entity_id(hass, "sensor", "phenomenon_today"))
    tomorrow = entity_id(hass, "sensor", "phenomenon_tomorrow")
    assert today.state == STATE_UNKNOWN
    assert hass.states.get(tomorrow).state == "Szeles nap"


async def test_several_phenomena_on_one_day(
    hass: HomeAssistant, setup_integration: Callable
) -> None:
    """The state lists every phenomenon of the day once."""
    entry = await setup_integration()
    coordinator = entry.runtime_data.coordinator
    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "daily_warnings": [
                {"date": day, "type": "general", "description": description}
                for day, description in (
                    ("2026-12-19", "Hidegfront"),
                    ("2026-12-19", "Szeles nap"),
                    ("2026-12-19", "Szeles nap"),
                    ("2026-12-20", "Köd"),
                )
            ],
        }
    )
    await hass.async_block_till_done()
    for key, expected in (
        ("phenomenon_today", "none"),
        ("phenomenon_tomorrow", "Hidegfront, Szeles nap"),
        ("next_phenomenon", "Hidegfront, Szeles nap"),
    ):
        assert hass.states.get(entity_id(hass, "sensor", key)).state == expected


async def test_alert_levels(
    hass: HomeAssistant,
    setup_integration: Callable,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Every alert type has a sensor with its level."""
    entry = await setup_integration()
    fog = hass.states.get(entity_id(hass, "sensor", "alert_fog"))
    assert fog.state == "yellow"
    assert fog.attributes["now"] is None
    assert fog.attributes["today"] == "yellow"
    assert fog.attributes["options"] == ["none", "yellow", "orange", "red"]
    wind = entity_id(hass, "sensor", "alert_wind")
    assert hass.states.get(wind).state == "none"

    payload = json.loads(pages[Page.ALERTS])
    payload["alert"]["now"][1]["level"] = 3
    del payload["alert"]["today"][6]
    pages[Page.ALERTS] = json.dumps(payload)
    freezer.tick(dt.timedelta(minutes=15))
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(wind).state == "red"
    assert hass.states.get(fog.entity_id).state == STATE_UNKNOWN


async def test_alert_levels_in_an_api_outage(
    hass: HomeAssistant,
    setup_integration: Callable,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The API is optional; its last levels are only kept for an hour."""
    content = pages[Page.ALERTS]
    pages[Page.ALERTS] = IdokepApiClientCommunicationError("down")
    entry = await setup_integration()
    coordinator = entry.runtime_data.coordinator
    fog = entity_id(hass, "sensor", "alert_fog")
    temperature = entity_id(hass, "sensor", "temperature")
    assert hass.states.get(fog).state == STATE_UNAVAILABLE
    assert hass.states.get(temperature).state == "7"

    async def refresh_after(delta: dt.timedelta) -> None:
        freezer.tick(delta)
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    pages[Page.ALERTS] = content
    await refresh_after(dt.timedelta(minutes=15))
    assert hass.states.get(fog).state == "yellow"

    pages[Page.ALERTS] = '{"error": {"message": "Nincs ilyen város!"}}'
    await refresh_after(dt.timedelta(minutes=60))
    assert hass.states.get(fog).state == "yellow"
    await refresh_after(dt.timedelta(minutes=1))
    assert hass.states.get(fog).state == STATE_UNAVAILABLE
    assert hass.states.get(temperature).state == "7"
