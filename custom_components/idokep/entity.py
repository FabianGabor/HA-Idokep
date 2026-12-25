"""Base entity for idokep."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from slugify import slugify

from .api import Page, page_url
from .const import ATTRIBUTION, CONF_LOCATION, DOMAIN, NAME
from .coordinator import IdokepDataUpdateCoordinator
from .parser import normalize_location

if TYPE_CHECKING:
    from .data import IdokepConfigEntry


def location_unique_id(location: str) -> str:
    """Return the config entry unique_id of a location."""
    return slugify(normalize_location(location))


def weather_unique_id(entry_id: str, location: str) -> str:
    """Return the weather entity unique_id (format kept from earlier versions)."""
    return f"{entry_id}_weather_{slugify(location, separator='_') or 'unknown'}"


def location_device_info(entry: IdokepConfigEntry) -> DeviceInfo:
    """Return the service device of a location."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        # Entity IDs of new entities start with the device name.
        name=f"{NAME} {entry.data[CONF_LOCATION]}",
        manufacturer=NAME,
        model="Weather forecast",
        entry_type=DeviceEntryType.SERVICE,
        configuration_url=page_url(Page.CURRENT, entry.data[CONF_LOCATION]),
    )


class IdokepEntity(CoordinatorEntity[IdokepDataUpdateCoordinator]):
    """Common base for all Időkép entities."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator: IdokepDataUpdateCoordinator) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self._attr_device_info = location_device_info(coordinator.config_entry)
