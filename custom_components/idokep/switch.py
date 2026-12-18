"""Switch platform for idokep (legacy entity kept for backward compatibility)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription

from .entity import IdokepEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import IdokepDataUpdateCoordinator
    from .data import IdokepConfigEntry

PARALLEL_UPDATES = 0

# Older versions created this entity without a unique_id, so its entity_id was
# derived from the name alone. Suggesting it keeps automations working.
LEGACY_ENTITY_ID = "switch.integration_switch"

LEGACY_SWITCH_DESCRIPTION = SwitchEntityDescription(
    key="idokep",
    translation_key="idokep",
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: IdokepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the switch platform."""
    async_add_entities(
        [IdokepSwitch(entry.runtime_data.coordinator, LEGACY_SWITCH_DESCRIPTION)]
    )


class IdokepSwitch(IdokepEntity, SwitchEntity):
    """Legacy switch: always off, toggling it requests a data refresh."""

    _attr_is_on = False

    def __init__(
        self,
        coordinator: IdokepDataUpdateCoordinator,
        entity_description: SwitchEntityDescription,
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)
        self.entity_description = entity_description
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{entity_description.key}"
        )
        self.entity_id = LEGACY_ENTITY_ID

    async def async_turn_on(self, **kwargs: Any) -> None:  # noqa: ARG002
        """Request a data refresh."""
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:  # noqa: ARG002
        """Request a data refresh."""
        await self.coordinator.async_request_refresh()
