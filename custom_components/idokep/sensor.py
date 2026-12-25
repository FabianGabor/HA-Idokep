"""Sensor platform for idokep."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import ATTRIBUTION
from .entity import IdokepEntity, location_device_info
from .observations import (
    IdokepObservationCoordinator,
    async_get_observation_coordinator,
    nearby_observations,
)
from .parser import BUDAPEST_TZ, CONDITIONS, map_condition

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import date, datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import IdokepDataUpdateCoordinator
    from .data import IdokepConfigEntry

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class IdokepSensorEntityDescription(SensorEntityDescription):
    """Describes an Időkép sensor."""

    value_fn: Callable[[dict[str, Any]], str | int | date | datetime | None]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None
    required_key: str | None = None


def _upcoming_warnings(data: dict[str, Any]) -> list[dict[str, Any]]:
    today = dt_util.utcnow().astimezone(BUDAPEST_TZ).date().isoformat()
    return [w for w in data.get("daily_warnings") or [] if w["date"] >= today]


def _next_warning_date(data: dict[str, Any]) -> date | None:
    upcoming = _upcoming_warnings(data)
    return dt_util.parse_date(upcoming[0]["date"]) if upcoming else None


def _get(key: str) -> Callable[[dict[str, Any]], Any]:
    return lambda data: data.get(key)


SENSOR_DESCRIPTIONS: tuple[IdokepSensorEntityDescription, ...] = (
    IdokepSensorEntityDescription(
        key="temperature",
        translation_key="temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_get("temperature"),
    ),
    IdokepSensorEntityDescription(
        key="condition",
        translation_key="condition",
        device_class=SensorDeviceClass.ENUM,
        options=list(CONDITIONS),
        value_fn=_get("condition"),
    ),
    IdokepSensorEntityDescription(
        key="condition_hu",
        translation_key="condition_hu",
        entity_registry_enabled_default=False,
        value_fn=_get("condition_hu"),
    ),
    IdokepSensorEntityDescription(
        key="sunrise",
        translation_key="sunrise",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_get("sunrise"),
    ),
    IdokepSensorEntityDescription(
        key="sunset",
        translation_key="sunset",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_get("sunset"),
    ),
    IdokepSensorEntityDescription(
        key="short_forecast",
        translation_key="short_forecast",
        value_fn=_get("short_forecast"),
    ),
    IdokepSensorEntityDescription(
        key="next_daily_warning",
        translation_key="next_daily_warning",
        device_class=SensorDeviceClass.DATE,
        value_fn=_next_warning_date,
        attrs_fn=lambda data: {"warnings": _upcoming_warnings(data)},
        required_key="daily_warnings",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IdokepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        IdokepSensor(coordinator, description) for description in SENSOR_DESCRIPTIONS
    )
    async_add_entities(
        [IdokepNearestObservationSensor(async_get_observation_coordinator(hass), entry)]
    )


class IdokepSensor(IdokepEntity, SensorEntity):
    """Időkép sensor."""

    entity_description: IdokepSensorEntityDescription
    _unrecorded_attributes = frozenset({"warnings"})

    def __init__(
        self,
        coordinator: IdokepDataUpdateCoordinator,
        entity_description: IdokepSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = entity_description
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{entity_description.key}"
        )

    @property
    def available(self) -> bool:
        """Tell missing page content apart from an empty value where it matters."""
        key = self.entity_description.required_key
        return super().available and (key is None or key in self.coordinator.data)

    @property
    def native_value(self) -> str | int | date | datetime | None:
        """Return the sensor value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the details of sensors that have any."""
        if (attrs_fn := self.entity_description.attrs_fn) is None:
            return None
        return attrs_fn(self.coordinator.data)


class IdokepNearestObservationSensor(
    CoordinatorEntity[IdokepObservationCoordinator], SensorEntity
):
    """What the observer nearest to the configured point reports."""

    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_has_entity_name = True

    _attr_translation_key = "nearest_observation"

    def __init__(
        self, coordinator: IdokepObservationCoordinator, entry: IdokepConfigEntry
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._entry = entry
        self._attr_options = list(CONDITIONS)
        self._attr_device_info = location_device_info(entry)
        self._attr_unique_id = f"{entry.entry_id}_nearest_observation"
        self._update_observation()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_observation()
        super()._handle_coordinator_update()

    def _update_observation(self) -> None:
        nearby = nearby_observations(
            self.coordinator.hass, self._entry, self.coordinator.data
        )
        if not nearby:
            self._attr_native_value = None
            self._attr_extra_state_attributes = {}
            return
        nearest = nearby[0]
        self._attr_native_value = map_condition(nearest["description"])
        self._attr_extra_state_attributes = {
            "place": nearest["place"],
            "distance": nearest["distance"],
            "observed_at": nearest["observed_at"].isoformat(),
            "description": nearest["description"],
            "temperature": nearest["temperature"],
        }
