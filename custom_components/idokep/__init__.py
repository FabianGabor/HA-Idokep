"""The Időkép integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import IdokepApiClient
from .const import (
    CONF_LOCATION,
    DOMAIN,
    LOGGER,
    SUCCESSOR_GUIDE_URL,
    SUCCESSOR_HACS_URL,
    SUCCESSOR_ISSUE_ID,
)
from .coordinator import (
    IdokepDataUpdateCoordinator,
    location_issue_id,
)
from .data import IdokepData
from .entity import location_unique_id, weather_unique_id
from .observations import async_get_observation_coordinator
from .stations import async_reload_on_station_change, create_station_coordinators

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import IdokepConfigEntry

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CAMERA,
    Platform.GEO_LOCATION,
    Platform.SENSOR,
    Platform.WEATHER,
]


async def async_setup_entry(hass: HomeAssistant, entry: IdokepConfigEntry) -> bool:
    """Set up Időkép from a config entry."""
    _async_announce_successor(hass)
    _async_clear_legacy_parse_issue(hass, entry)
    _async_migrate_entry_unique_id(hass, entry)
    client = IdokepApiClient(async_get_clientsession(hass), entry.data[CONF_LOCATION])
    coordinator = IdokepDataUpdateCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    stations = create_station_coordinators(hass, entry)
    entry.runtime_data = IdokepData(
        client=client, coordinator=coordinator, stations=stations
    )
    entry.async_on_unload(async_reload_on_station_change(hass, entry))

    _async_migrate_weather_unique_id(hass, entry)
    _async_remove_daily_warning_entities(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_remove_legacy_weather_device(hass, entry)
    # Not awaited: the map is optional and must not delay or fail the setup.
    # Not tied to the entry either, because other entries share the download.
    hass.async_create_background_task(
        async_get_observation_coordinator(hass).async_request_refresh(),
        "idokep observations",
    )
    # Stations are optional too; their entities appear with the first measurements.
    for station in stations.values():
        entry.async_create_background_task(
            hass, station.async_refresh(), f"idokep station {station.subentry.title}"
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: IdokepConfigEntry) -> bool:
    """Unload a config entry."""
    # A reload keeps the notice, so that ignoring it lasts.
    if entry.disabled_by:
        _async_withdraw_successor_notice(hass, entry)
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: IdokepConfigEntry) -> None:
    """Clean up repair issues when an entry is removed."""
    _async_clear_legacy_parse_issue(hass, entry)
    ir.async_delete_issue(hass, DOMAIN, location_issue_id(entry.entry_id))
    _async_withdraw_successor_notice(hass, entry)


def _async_announce_successor(hass: HomeAssistant) -> None:
    """Point to the new integration; one repair issue for all locations."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        SUCCESSOR_ISSUE_ID,
        is_fixable=False,
        learn_more_url=SUCCESSOR_GUIDE_URL,
        severity=ir.IssueSeverity.WARNING,
        translation_key=SUCCESSOR_ISSUE_ID,
        translation_placeholders={"hacs_url": SUCCESSOR_HACS_URL},
    )


def _async_withdraw_successor_notice(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> None:
    """Remove the notice when the disabled or removed entry was the last active one."""
    if not any(
        other.entry_id != entry.entry_id
        for other in hass.config_entries.async_entries(DOMAIN, include_disabled=False)
    ):
        ir.async_delete_issue(hass, DOMAIN, SUCCESSOR_ISSUE_ID)


def _async_clear_legacy_parse_issue(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> None:
    """Remove old repairs for upstream parser failures, now reported in the log."""
    ir.async_delete_issue(hass, DOMAIN, f"parse_error_{entry.entry_id}")


def _async_migrate_entry_unique_id(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> None:
    """Give Budapest districts, once treated as Budapest, their own unique ID."""
    expected = location_unique_id(entry.data[CONF_LOCATION])
    if entry.unique_id != expected and not any(
        other.unique_id == expected
        for other in hass.config_entries.async_entries(DOMAIN)
    ):
        hass.config_entries.async_update_entry(entry, unique_id=expected)


def _async_migrate_weather_unique_id(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> None:
    """Keep the weather entity when the location was reconfigured."""
    registry = er.async_get(hass)
    expected = weather_unique_id(entry.entry_id, entry.data[CONF_LOCATION])
    prefix = f"{entry.entry_id}_weather_"
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            reg_entry.domain == Platform.WEATHER
            and reg_entry.unique_id.startswith(prefix)
            and reg_entry.unique_id != expected
            and not registry.async_get_entity_id(Platform.WEATHER, DOMAIN, expected)
        ):
            LOGGER.debug("Migrating %s unique_id to %s", reg_entry.entity_id, expected)
            registry.async_update_entity(reg_entry.entity_id, new_unique_id=expected)


def _async_remove_daily_warning_entities(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> None:
    """Remove the 2026.12.1 beta entities replaced by the phenomenon sensors."""
    registry = er.async_get(hass)
    for platform, key in (
        (Platform.BINARY_SENSOR, "daily_warning_today"),
        (Platform.BINARY_SENSOR, "daily_warning_tomorrow"),
        (Platform.SENSOR, "next_daily_warning"),
    ):
        if entity_id := registry.async_get_entity_id(
            platform, DOMAIN, f"{entry.entry_id}_{key}"
        ):
            registry.async_remove(entity_id)


def _async_remove_legacy_weather_device(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> None:
    """Remove the per-location device older versions created for the weather entity."""
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if any(
            domain == DOMAIN and ident.startswith(f"{entry.entry_id}_")
            for domain, ident in device.identifiers
        ) and not er.async_entries_for_device(
            entity_registry, device.id, include_disabled_entities=True
        ):
            device_registry.async_remove_device(device.id)
