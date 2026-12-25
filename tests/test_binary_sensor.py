"""Tests for the binary sensor platform."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant

from custom_components.idokep.api import IdokepApiClientCommunicationError, Page
from custom_components.idokep.binary_sensor import storm_expected

from .conftest import load_fixture
from .helpers import entity_id

NOW = dt.datetime(2026, 12, 18, 16, 30, tzinfo=dt.UTC)
ALERTS = [
    {"level": "yellow", "type": "wind", "description": "a", "icon_url": None},
    {"level": "red", "type": "heat", "description": "b", "icon_url": None},
]


@pytest.mark.parametrize(
    ("offset", "condition", "expected"),
    [
        (dt.timedelta(minutes=30), "lightning-rainy", True),
        (dt.timedelta(minutes=-30), "lightning", True),
        (dt.timedelta(hours=1), "lightning", True),
        (dt.timedelta(hours=2), "lightning", False),
        (dt.timedelta(hours=-1), "lightning", False),
        (dt.timedelta(minutes=30), "rainy", False),
    ],
)
def test_storm_expected(
    offset: dt.timedelta, condition: str, *, expected: bool
) -> None:
    """Only thunderstorms within the next hour turn the sensor on."""
    data = {
        "hourly_forecast": [
            {"datetime": (NOW + offset).isoformat(), "condition": condition}
        ]
    }
    assert storm_expected(data, NOW) is expected
    assert storm_expected({}, NOW) is False


async def test_alert_sensors(hass: HomeAssistant, setup_integration: Callable) -> None:
    """Alert sensors reflect the alerts on the hourly page."""
    entry = await setup_integration()
    for key in ("weather_alert", "alert_yellow", "alert_orange", "alert_red"):
        assert hass.states.get(entity_id(hass, "binary_sensor", key)).state == (
            STATE_OFF
        )
    assert hass.states.get(entity_id(hass, "binary_sensor", "storm_expected_1h"))

    coordinator = entry.runtime_data.coordinator
    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "alerts": ALERTS,
            "alerts_by_level": {
                "yellow": [ALERTS[0]],
                "orange": [],
                "red": [ALERTS[1]],
            },
        }
    )
    await hass.async_block_till_done()

    alert = hass.states.get(entity_id(hass, "binary_sensor", "weather_alert"))
    assert alert.state == STATE_ON
    assert alert.attributes["alert_count"] == 2
    assert alert.attributes["yellow_alerts"] == 1
    assert alert.attributes["orange_alerts"] == 0
    assert alert.attributes["red_alerts"] == 1
    assert alert.attributes["alerts"] == ALERTS

    red = hass.states.get(entity_id(hass, "binary_sensor", "alert_red"))
    assert red.state == STATE_ON
    assert red.attributes["alert_count"] == 1
    orange = hass.states.get(entity_id(hass, "binary_sensor", "alert_orange"))
    assert orange.state == STATE_OFF


async def test_connectivity_sensor(
    hass: HomeAssistant, setup_integration: Callable, pages: dict
) -> None:
    """The connectivity sensor stays available and reports outages."""
    entry = await setup_integration()
    connectivity = entity_id(hass, "binary_sensor", "idokep_connectivity")
    assert hass.states.get(connectivity).state == STATE_ON

    pages[Page.CURRENT] = IdokepApiClientCommunicationError("down")
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(connectivity)
    assert state.state == STATE_OFF
    assert "alert_count" not in state.attributes


async def test_alert_sensors_unavailable_without_fresh_hourly_data(
    hass: HomeAssistant,
    setup_integration: Callable,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Alert states are unavailable at cold start and after forecast expiry."""
    pages[Page.HOURLY] = IdokepApiClientCommunicationError("down")
    entry = await setup_integration()
    alert_entity = entity_id(hass, "binary_sensor", "weather_alert")
    assert hass.states.get(alert_entity).state == STATE_UNAVAILABLE

    pages[Page.HOURLY] = load_fixture("hourly_budapest.html")
    await entry.runtime_data.coordinator.async_refresh()
    assert hass.states.get(alert_entity).state == STATE_OFF

    pages[Page.HOURLY] = IdokepApiClientCommunicationError("down")
    freezer.tick(dt.timedelta(hours=2))
    await entry.runtime_data.coordinator.async_refresh()
    assert hass.states.get(alert_entity).state == STATE_UNAVAILABLE


async def test_daily_warnings(
    hass: HomeAssistant,
    setup_integration: Callable,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Daily warnings follow the calendar day and the current page."""
    entry = await setup_integration()
    today = entity_id(hass, "binary_sensor", "daily_warning_today")
    tomorrow = entity_id(hass, "binary_sensor", "daily_warning_tomorrow")
    upcoming = entity_id(hass, "sensor", "next_daily_warning")

    assert hass.states.get(today).state == STATE_ON
    assert hass.states.get(today).attributes["warnings"] == [
        {"date": "2026-12-18", "type": "fog", "description": "Köd"}
    ]
    assert hass.states.get(tomorrow).attributes["warnings"][0]["type"] == "wind"
    assert hass.states.get(upcoming).state == "2026-12-18"
    assert len(hass.states.get(upcoming).attributes["warnings"]) == 5

    # 23:30 UTC on the 22nd is already the 23rd in Hungary.
    freezer.move_to("2026-12-22T23:30:00+00:00")
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(today).state == STATE_OFF
    assert hass.states.get(upcoming).state == STATE_UNKNOWN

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


async def test_daily_warnings_without_todays_column(
    hass: HomeAssistant, setup_integration: Callable, pages: dict
) -> None:
    """Today's warnings survive the evening page."""
    entry = await setup_integration()
    pages[Page.CURRENT] = _without_first_column(pages[Page.CURRENT])
    for _ in range(2):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        today = hass.states.get(entity_id(hass, "binary_sensor", "daily_warning_today"))
        assert today.state == STATE_ON
        assert today.attributes["warnings"][0]["type"] == "fog"
        upcoming = hass.states.get(entity_id(hass, "sensor", "next_daily_warning"))
        assert upcoming.state == "2026-12-18"


async def test_daily_warnings_unknown_after_evening_start(
    hass: HomeAssistant, setup_integration: Callable, pages: dict
) -> None:
    """Without an earlier page today is unknown, not free of warnings."""
    pages[Page.CURRENT] = _without_first_column(pages[Page.CURRENT])
    await setup_integration()
    today = hass.states.get(entity_id(hass, "binary_sensor", "daily_warning_today"))
    tomorrow = entity_id(hass, "binary_sensor", "daily_warning_tomorrow")
    assert today.state == STATE_UNKNOWN
    assert hass.states.get(tomorrow).state == STATE_ON
