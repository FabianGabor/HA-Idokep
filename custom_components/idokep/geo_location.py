"""Geolocation platform for idokep: observations for the map card."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import UnitOfLength
from homeassistant.core import callback
from homeassistant.util import slugify

from .const import ATTRIBUTION, CONF_LOCATION, DOMAIN
from .observations import (
    IdokepObservationCoordinator,
    async_get_observation_coordinator,
    nearby_observations,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .data import IdokepConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IdokepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Keep one entity per nearby observer."""
    coordinator = async_get_observation_coordinator(hass)
    location: str = entry.data[CONF_LOCATION]
    entities: dict[str, IdokepObservation] = {}

    @callback
    def update() -> None:
        if entry.state is ConfigEntryState.UNLOAD_IN_PROGRESS:
            return
        if not coordinator.last_update_success:
            for entity in entities.values():
                entity.async_write_ha_state()
            return
        nearby = {
            item["observer"]: item
            for item in nearby_observations(hass, entry, coordinator.data)
        }
        for observer in entities.keys() - nearby.keys():
            entry.async_create_task(
                hass, entities.pop(observer).async_remove(force_remove=True)
            )
        new: list[IdokepObservation] = []
        for observer, item in nearby.items():
            if (known := entities.get(observer)) is not None:
                known.set_observation(item)
                known.async_write_ha_state()
            else:
                entities[observer] = IdokepObservation(coordinator, location, item)
                new.append(entities[observer])
        async_add_entities(new)

    entry.async_on_unload(coordinator.async_add_listener(update))
    update()


class IdokepObservation(GeolocationEvent):
    """
    One observation on the map.

    Observations come and go, so they have no unique ID and are not kept in the
    entity registry.
    """

    _attr_attribution = ATTRIBUTION
    _attr_should_poll = False
    _attr_unit_of_measurement = UnitOfLength.KILOMETERS

    def __init__(
        self,
        coordinator: IdokepObservationCoordinator,
        location: str,
        observation: dict[str, Any],
    ) -> None:
        """Initialize the observation."""
        self._coordinator = coordinator
        self._location = location
        self._attr_source = f"{DOMAIN}_{slugify(location)}"
        self.set_observation(observation)

    @callback
    def set_observation(self, observation: dict[str, Any]) -> None:
        """Use the latest observation of the same observer."""
        # The state is always the distance: Home Assistant does not allow another.
        self._attr_name = observation["place"]
        self._attr_latitude = observation["latitude"]
        self._attr_longitude = observation["longitude"]
        self._attr_distance = observation["distance"]
        self._attr_entity_picture = observation["icon_url"]
        self._attr_extra_state_attributes = {
            "place": observation["place"],
            "description": observation["description"],
            "temperature": observation["temperature"],
            "observed_at": observation["observed_at"].isoformat(),
        }

    @property
    def suggested_object_id(self) -> str | None:
        """Tell the observations of the configured locations apart."""
        return f"{DOMAIN} {self._location} {self.name}"

    @property
    def available(self) -> bool:
        """Hide the observations when they can't be updated."""
        return self._coordinator.last_update_success
