"""Weather observations shown on the Időkép map (idokep.hu/idokep)."""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Any

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_RADIUS
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.singleton import singleton
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance

from .api import (
    IdokepApiClientCommunicationError,
    IdokepApiClientRateLimitError,
    async_get_bytes,
)
from .const import (
    DEFAULT_OBSERVATION_RADIUS,
    DOMAIN,
    LOGGER,
    OBSERVATION_UPDATE_INTERVAL,
    OBSERVATIONS_URL,
)
from .parser import IdokepParseError, parse_observations

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import IdokepConfigEntry


# The map lists about the last hour. Older items mean that the file is stuck.
_MAX_AGE = dt.timedelta(hours=2)


class IdokepObservationCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """
    Fetch the nationwide observations, shared by all config entries.

    It only polls while an entity listens to it.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize without downloading anything."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=None,
            name=f"{DOMAIN} observations",
            update_interval=OBSERVATION_UPDATE_INTERVAL,
            always_update=False,
            # In the background, so a slow download can't hold up the startup.
            request_refresh_debouncer=Debouncer(
                hass, LOGGER, cooldown=10, immediate=True, background=True
            ),
        )
        self.data = []

    async def _async_update_data(self) -> list[dict[str, Any]]:
        try:
            content = await async_get_bytes(
                async_get_clientsession(self.hass), OBSERVATIONS_URL
            )
            observations = await self.hass.async_add_executor_job(
                parse_observations, content
            )
        except IdokepApiClientRateLimitError as err:
            raise UpdateFailed(str(err), retry_after=err.retry_after) from err
        except (IdokepApiClientCommunicationError, IdokepParseError) as err:
            raise UpdateFailed(str(err)) from err
        oldest = dt_util.utcnow() - _MAX_AGE
        return [item for item in observations if item["observed_at"] >= oldest]


@callback
@singleton(f"{DOMAIN}_observations")
def async_get_observation_coordinator(
    hass: HomeAssistant,
) -> IdokepObservationCoordinator:
    """Return the coordinator shared by all config entries."""
    return IdokepObservationCoordinator(hass)


def observation_area(
    hass: HomeAssistant, entry: IdokepConfigEntry
) -> tuple[float, float, float]:
    """Return latitude, longitude and radius (m), by default around the home."""
    return (
        entry.options.get(CONF_LATITUDE, hass.config.latitude),
        entry.options.get(CONF_LONGITUDE, hass.config.longitude),
        entry.options.get(CONF_RADIUS, DEFAULT_OBSERVATION_RADIUS),
    )


def nearby_observations(
    hass: HomeAssistant, entry: IdokepConfigEntry, observations: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Return the observations in the entry's area with their distance, sorted."""
    latitude, longitude, radius = observation_area(hass, entry)
    nearby = [
        {**item, "distance": round(meters / 1000, 1)}
        for item in observations
        if (
            meters := distance(latitude, longitude, item["latitude"], item["longitude"])
        )
        is not None
        and meters <= radius
    ]
    return sorted(nearby, key=lambda item: item["distance"])
