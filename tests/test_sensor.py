"""Tests for the sensor platform."""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.const import STATE_UNAVAILABLE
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
