"""Binary sensor platform for idokep."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .api import Page
from .entity import IdokepEntity
from .parser import BUDAPEST_TZ

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import IdokepDataUpdateCoordinator
    from .data import IdokepConfigEntry

PARALLEL_UPDATES = 0

STORM_CONDITIONS = frozenset({"lightning", "lightning-rainy"})
_ONE_HOUR = dt.timedelta(hours=1)


def storm_expected(data: dict[str, Any], now: dt.datetime | None = None) -> bool:
    """Return True if a thunderstorm is forecast for the current or next hour."""
    now = now or dt_util.utcnow()
    for item in data.get("hourly_forecast") or []:
        if item.get("condition") not in STORM_CONDITIONS:
            continue
        if (
            now - _ONE_HOUR
            < dt.datetime.fromisoformat(item["datetime"])
            <= now + _ONE_HOUR
        ):
            return True
    return False


def _level_alerts(data: dict[str, Any], level: str) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = (data.get("alerts_by_level") or {}).get(level, [])
    return alerts


def _all_alerts_attrs(data: dict[str, Any]) -> dict[str, Any]:
    alerts = data.get("alerts") or []
    return {
        "alert_count": len(alerts),
        "yellow_alerts": len(_level_alerts(data, "yellow")),
        "orange_alerts": len(_level_alerts(data, "orange")),
        "red_alerts": len(_level_alerts(data, "red")),
        "alerts": alerts,
    }


def _level_attrs(level: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    def attrs(data: dict[str, Any]) -> dict[str, Any]:
        alerts = _level_alerts(data, level)
        return {"alert_count": len(alerts), "alerts": alerts}

    return attrs


def _level_is_on(level: str) -> Callable[[dict[str, Any]], bool]:
    return lambda data: bool(_level_alerts(data, level))


def daily_warnings(
    data: dict[str, Any], days_ahead: int, now: dt.datetime | None = None
) -> list[dict[str, Any]] | None:
    """Return the warnings for today (0) or a later day, None if not covered."""
    local_now = (now or dt_util.utcnow()).astimezone(BUDAPEST_TZ)
    day = (local_now.date() + dt.timedelta(days=days_ahead)).isoformat()
    if day < data["daily_warnings_from"]:
        return None
    return [w for w in data["daily_warnings"] if w["date"] == day]


def _has_daily_warning(days_ahead: int) -> Callable[[dict[str, Any]], bool | None]:
    def is_on(data: dict[str, Any]) -> bool | None:
        warnings = daily_warnings(data, days_ahead)
        return None if warnings is None else bool(warnings)

    return is_on


def _daily_warning_attrs(
    days_ahead: int,
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    return lambda data: {"warnings": daily_warnings(data, days_ahead)}


@dataclass(frozen=True, kw_only=True)
class IdokepBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describes an Időkép binary sensor."""

    is_on_fn: Callable[[dict[str, Any]], bool | None]
    attrs_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


ALERT_DESCRIPTIONS: tuple[IdokepBinarySensorEntityDescription, ...] = (
    IdokepBinarySensorEntityDescription(
        key="storm_expected_1h",
        translation_key="storm_expected_1h",
        device_class=BinarySensorDeviceClass.SAFETY,
        is_on_fn=storm_expected,
    ),
    IdokepBinarySensorEntityDescription(
        key="weather_alert",
        translation_key="weather_alert",
        device_class=BinarySensorDeviceClass.SAFETY,
        is_on_fn=lambda data: bool(data.get("alerts")),
        attrs_fn=_all_alerts_attrs,
    ),
    *(
        IdokepBinarySensorEntityDescription(
            key=f"alert_{level}",
            translation_key=f"alert_{level}",
            device_class=BinarySensorDeviceClass.SAFETY,
            is_on_fn=_level_is_on(level),
            attrs_fn=_level_attrs(level),
        )
        for level in ("yellow", "orange", "red")
    ),
)

DAILY_WARNING_DESCRIPTIONS: tuple[IdokepBinarySensorEntityDescription, ...] = tuple(
    IdokepBinarySensorEntityDescription(
        key=key,
        translation_key=key,
        device_class=BinarySensorDeviceClass.SAFETY,
        is_on_fn=_has_daily_warning(days_ahead),
        attrs_fn=_daily_warning_attrs(days_ahead),
    )
    for days_ahead, key in enumerate(("daily_warning_today", "daily_warning_tomorrow"))
)

CONNECTIVITY_DESCRIPTION = BinarySensorEntityDescription(
    key="idokep_connectivity",
    translation_key="idokep_connectivity",
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: IdokepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary_sensor platform."""
    coordinator = entry.runtime_data.coordinator
    entities: list[BinarySensorEntity] = [
        IdokepConnectivityBinarySensor(coordinator, CONNECTIVITY_DESCRIPTION)
    ]
    entities.extend(
        IdokepBinarySensor(coordinator, description)
        for description in ALERT_DESCRIPTIONS
    )
    entities.extend(
        IdokepDailyWarningBinarySensor(coordinator, description)
        for description in DAILY_WARNING_DESCRIPTIONS
    )
    async_add_entities(entities)


class IdokepBinarySensor(IdokepEntity, BinarySensorEntity):
    """Időkép alert/forecast binary sensor."""

    entity_description: IdokepBinarySensorEntityDescription
    _unrecorded_attributes = frozenset({"alerts", "warnings"})

    def __init__(
        self,
        coordinator: IdokepDataUpdateCoordinator,
        entity_description: BinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator)
        self.entity_description = entity_description  # type: ignore[assignment]
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{entity_description.key}"
        )

    @property
    def available(self) -> bool:
        """Only report forecast-derived states while the hourly page is fresh."""
        return super().available and self.coordinator.is_section_fresh(Page.HOURLY)

    @property
    def is_on(self) -> bool | None:
        """Return True if the condition is active."""
        return self.entity_description.is_on_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return alert details."""
        if (attrs_fn := self.entity_description.attrs_fn) is None:
            return None
        return attrs_fn(self.coordinator.data)


class IdokepDailyWarningBinarySensor(IdokepBinarySensor):
    """Reports the warnings of one day from the current conditions page."""

    @property
    def available(self) -> bool:
        """Follow the current page, which is required for every update."""
        return (
            self.coordinator.last_update_success
            and "daily_warnings" in self.coordinator.data
        )


class IdokepConnectivityBinarySensor(IdokepBinarySensor):
    """Reports whether the last update from idokep.hu succeeded."""

    @property
    def available(self) -> bool:
        """Stay available so the outage itself is visible."""
        return True

    @property
    def is_on(self) -> bool:
        """Return True if the last update succeeded."""
        return self.coordinator.last_update_success

    @property
    def extra_state_attributes(self) -> None:
        """No attributes."""
        return None
