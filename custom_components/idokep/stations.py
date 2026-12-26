"""Measurements of the private weather stations connected to Időkép."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from urllib.parse import unquote

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    IdokepApiClientCommunicationError,
    IdokepApiClientRateLimitError,
    async_get_station,
    station_page_url,
)
from .const import (
    CONF_PRIORITY,
    CONF_USER,
    DOMAIN,
    LOGGER,
    NAME,
    STATION_UPDATE_INTERVAL,
    SUBENTRY_STATION,
)
from .parser import IdokepParseError, parse_station

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry, ConfigSubentry
    from homeassistant.core import CALLBACK_TYPE, HomeAssistant

    from .data import IdokepConfigEntry


def station_user(text: str) -> str:
    """Return the Időkép user name from a name or the address of a station page."""
    text = text.strip()
    if "/" not in text:
        return text
    path = text.partition("?")[0].partition("#")[0].rstrip("/")
    return unquote(path.rpartition("/")[2]).strip()


async def async_fetch_station(hass: HomeAssistant, user: str) -> dict[str, Any]:
    """Download and parse the measurements of a user's station."""
    content = await async_get_station(async_get_clientsession(hass), user)
    station: dict[str, Any] = await hass.async_add_executor_job(
        parse_station, content, dt_util.utcnow()
    )
    return station


def _coordinator_name(subentry: ConfigSubentry) -> str:
    return f"{DOMAIN} station {subentry.title}"


def _stations_in_order(entry: ConfigEntry) -> list[ConfigSubentry]:
    """Return the stations by priority; those without one follow as they were added."""
    return sorted(
        entry.get_subentries_of_type(SUBENTRY_STATION),
        key=lambda subentry: subentry.data.get(CONF_PRIORITY, float("inf")),
    )


def _loaded_state(entry: ConfigEntry) -> list[tuple[str, str]]:
    """Return what the entities depend on: the stations, their names and order."""
    return [
        (subentry.subentry_id, _coordinator_name(subentry))
        for subentry in _stations_in_order(entry)
    ]


class IdokepStationCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch the measurements of one station (a config subentry)."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: IdokepConfigEntry,
        subentry: ConfigSubentry,
    ) -> None:
        """Initialize without downloading anything."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=_coordinator_name(subentry),
            update_interval=STATION_UPDATE_INTERVAL,
            always_update=False,
        )
        self.subentry = subentry
        self.data = {"measured_at": None, "measurements": {}}

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device of the station."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.subentry.subentry_id)},
            name=f"{NAME} {self.subentry.title}",
            manufacturer=NAME,
            model="Weather station",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=station_page_url(self.subentry.data[CONF_USER]),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            station = await async_fetch_station(
                self.hass, self.subentry.data[CONF_USER]
            )
        except IdokepApiClientRateLimitError as err:
            raise UpdateFailed(str(err), retry_after=err.retry_after) from err
        except (IdokepApiClientCommunicationError, IdokepParseError) as err:
            raise UpdateFailed(str(err)) from err
        if station["station_id"] != self.subentry.unique_id:
            msg = f"Időkép returned another station ({station['station_id']})"
            raise UpdateFailed(msg)
        return station


def create_station_coordinators(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> dict[str, IdokepStationCoordinator]:
    """Return a coordinator for each station of the entry, the preferred one first."""
    return {
        subentry.subentry_id: IdokepStationCoordinator(hass, entry, subentry)
        for subentry in _stations_in_order(entry)
    }


@callback
def async_reload_on_station_change(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> CALLBACK_TYPE:
    """
    Reload the entry when a station is added, removed, renamed or reordered.

    An update listener would do the same, but Home Assistant does not allow it
    together with the automatic reload of the options and reconfigure flows. The signal
    is also sent when the entry gets loaded, which covers changes during the setup.
    """
    loaded = [
        (subentry_id, station.name)
        for subentry_id, station in entry.runtime_data.stations.items()
    ]

    @callback
    def changed(change: ConfigEntryChange, changed_entry: ConfigEntry) -> None:
        if (
            change is ConfigEntryChange.UPDATED
            and changed_entry is entry
            and entry.state is ConfigEntryState.LOADED
            and loaded != _loaded_state(entry)
        ):
            hass.config_entries.async_schedule_reload(entry.entry_id)

    return async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, changed)
