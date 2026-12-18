"""Tests for the binary sensor platform."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable

import pytest
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant

from custom_components.idokep.api import IdokepApiClientCommunicationError, Page
from custom_components.idokep.binary_sensor import storm_expected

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
