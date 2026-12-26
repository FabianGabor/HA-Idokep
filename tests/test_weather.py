"""Tests for the weather platform."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.weather import (
    DOMAIN as WEATHER_DOMAIN,
)
from homeassistant.components.weather import (
    SERVICE_GET_FORECASTS,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.idokep.const import DOMAIN
from custom_components.idokep.weather import to_forecast

from .conftest import ENTRY_ID

UNIQUE_ID = f"{ENTRY_ID}_weather_budapest"


def _weather_entity_id(hass: HomeAssistant) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("weather", DOMAIN, UNIQUE_ID)
    assert entity_id is not None
    return entity_id


async def test_weather_state(hass: HomeAssistant, setup_integration: Callable) -> None:
    """The weather entity exposes current conditions and extra attributes."""
    await setup_integration()
    state = hass.states.get(_weather_entity_id(hass))

    assert state.state == "cloudy"
    assert state.attributes["temperature"] == 7
    assert state.attributes["temperature_unit"] == "°C"
    assert state.attributes["precipitation"] == 0.0
    assert state.attributes["precipitation_probability"] is None
    assert state.attributes["short_forecast"] == "Melegfronti tünetek jelentkezhetnek"
    assert state.attributes["attribution"]
    assert state.attributes["supported_features"] == 3
    assert state.name == "Időkép Budapest"


async def test_forecasts(hass: HomeAssistant, setup_integration: Callable) -> None:
    """Daily and hourly forecasts are served through weather.get_forecasts."""
    await setup_integration()
    entity_id = _weather_entity_id(hass)
    state = hass.states.get(entity_id)

    daily = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {"entity_id": entity_id, "type": "daily"},
        blocking=True,
        return_response=True,
    )
    hourly = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {"entity_id": entity_id, "type": "hourly"},
        blocking=True,
        return_response=True,
    )
    assert len(daily[entity_id]["forecast"]) == 30
    assert len(hourly[entity_id]["forecast"]) == 36
    assert hourly[entity_id]["forecast"][0]["wind_description"] == "Mérsékelt déli szél"
    assert hourly[entity_id]["forecast"][0]["wind_bearing"] == 190
    assert all("wind_speed" in hour for hour in hourly[entity_id]["forecast"])
    assert hourly[entity_id]["forecast"][0]["wind_speed"] == 13
    assert state.attributes["wind_speed_unit"] == "km/h"
    assert daily[entity_id]["forecast"][3] == {
        "datetime": "2026-12-21",
        "temperature": 11,
        "templow": 10,
        "precipitation": 8.0,
        "condition": "rainy",
    }


@pytest.mark.parametrize(("unit", "expected"), [("km/h", [36, 0]), ("m/s", [10, 0])])
async def test_wind_speed_unit(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    setup_integration: Callable,
    unit: str,
    expected: list[float],
) -> None:
    """The speed is converted from km/h, and calm is not a missing value."""
    entry = await setup_integration()
    entity_id = _weather_entity_id(hass)
    entity_registry.async_update_entity_options(
        entity_id, WEATHER_DOMAIN, {"wind_speed_unit": unit}
    )
    coordinator = entry.runtime_data.coordinator
    first, second = coordinator.data["hourly_forecast"][:2]
    hours = [{**first, "wind_speed": 36}, {**second, "wind_speed": 0}]
    coordinator.async_set_updated_data({**coordinator.data, "hourly_forecast": hours})
    await hass.async_block_till_done()
    result = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {"entity_id": entity_id, "type": "hourly"},
        blocking=True,
        return_response=True,
    )
    speeds = [hour["wind_speed"] for hour in result[entity_id]["forecast"]]
    assert speeds == expected


async def test_sunny_at_night_is_clear_night(
    hass: HomeAssistant,
    setup_integration: Callable,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A sunny report after sunset is shown as clear-night."""
    hass.config.latitude, hass.config.longitude = 47.5, 19.04
    freezer.move_to("2026-12-18T22:00:00+00:00")
    entry = await setup_integration()
    coordinator = entry.runtime_data.coordinator
    coordinator.async_set_updated_data({**coordinator.data, "condition": "sunny"})
    await hass.async_block_till_done()

    assert hass.states.get(_weather_entity_id(hass)).state == "clear-night"


def test_to_forecast_drops_missing_values() -> None:
    """None values are omitted, empty lists become None."""
    assert to_forecast([]) is None
    assert to_forecast(
        [{"datetime": "2026-12-18", "temperature": 1, "condition": None}]
    ) == [{"datetime": "2026-12-18", "native_temperature": 1}]
