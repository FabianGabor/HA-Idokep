"""Diagnostics support for idokep."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import IdokepConfigEntry

_FORECAST_SAMPLE = 3


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001
    entry: IdokepConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry (no credentials are stored)."""
    coordinator = entry.runtime_data.coordinator
    current = coordinator.data or {}
    data: dict[str, object] = {
        key: current[key]
        for key in ("temperature", "condition", "precipitation")
        if key in current
    }
    for key in ("hourly_forecast", "daily_forecast"):
        if key in current:
            items = current[key]
            data[key] = {"count": len(items), "first": items[:_FORECAST_SAMPLE]}
    if "alerts_by_level" in current:
        data["alert_counts_by_level"] = {
            level: len(alerts) for level, alerts in current["alerts_by_level"].items()
        }
    if "alert_levels" in current:
        data["alert_levels"] = current["alert_levels"]
    return {
        "entry": {"entry_id": entry.entry_id},
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "last_exception": type(coordinator.last_exception).__name__
            if coordinator.last_exception
            else None,
            "update_interval": str(coordinator.update_interval),
            "parse_failures": coordinator.parse_failures,
            "failed_sections": sorted(coordinator.failed_sections),
            "section_retry_after": {
                str(page): retry_after.isoformat()
                for page, retry_after in coordinator.section_retry_after.items()
            },
            "section_fetched_at": {
                str(page): fetched.isoformat()
                for page, fetched in coordinator.section_fetched_at.items()
            },
        },
        "stations": [
            {
                "last_update_success": station.last_update_success,
                "measurements": sorted(station.data["measurements"]),
            }
            for station in entry.runtime_data.stations.values()
        ],
        "data": data,
    }
