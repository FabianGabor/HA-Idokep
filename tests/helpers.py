"""Test helpers."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.idokep.const import DOMAIN

from .conftest import ENTRY_ID


def entity_id(hass: HomeAssistant, platform: str, key: str) -> str:
    """Return the entity_id registered for an entity description key."""
    result = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{ENTRY_ID}_{key}"
    )
    assert result is not None, key
    return result
