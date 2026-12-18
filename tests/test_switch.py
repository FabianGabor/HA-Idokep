"""Tests for the legacy switch platform."""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock, patch

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.idokep.const import DOMAIN

from .conftest import ENTRY_ID

LEGACY_ENTITY_ID = "switch.integration_switch"


async def test_legacy_switch_keeps_entity_id(
    hass: HomeAssistant, setup_integration: Callable
) -> None:
    """The switch keeps the entity_id older versions derived from its name."""
    await setup_integration()

    registry_entry = er.async_get(hass).async_get(LEGACY_ENTITY_ID)
    assert registry_entry is not None
    assert registry_entry.unique_id == f"{ENTRY_ID}_idokep"
    assert hass.states.get(LEGACY_ENTITY_ID).state == STATE_OFF


async def test_legacy_switch_actions_request_refresh(
    hass: HomeAssistant, setup_integration: Callable
) -> None:
    """Toggling the switch only requests a refresh; it stays off."""
    entry = await setup_integration()
    coordinator = entry.runtime_data.coordinator

    with patch.object(coordinator, "async_request_refresh", AsyncMock()) as refresh:
        for service in (SERVICE_TURN_ON, SERVICE_TURN_OFF):
            await hass.services.async_call(
                SWITCH_DOMAIN,
                service,
                {ATTR_ENTITY_ID: LEGACY_ENTITY_ID},
                blocking=True,
            )

    assert refresh.await_count == 2
    assert hass.states.get(LEGACY_ENTITY_ID).state == STATE_OFF


async def test_legacy_switch_multiple_entries(
    hass: HomeAssistant, setup_integration: Callable
) -> None:
    """A second location gets a suffixed entity_id, as in older versions."""
    await setup_integration()
    second = MockConfigEntry(
        domain=DOMAIN,
        title="Szeged",
        unique_id="szeged",
        data={"location": "Szeged"},
    )
    second.add_to_hass(hass)
    assert await hass.config_entries.async_setup(second.entry_id)
    await hass.async_block_till_done()

    assert (
        er.async_get(hass).async_get_entity_id(
            SWITCH_DOMAIN, DOMAIN, f"{second.entry_id}_idokep"
        )
        == f"{LEGACY_ENTITY_ID}_2"
    )
