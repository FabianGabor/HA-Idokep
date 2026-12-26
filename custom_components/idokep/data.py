"""Custom types for idokep."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry

if TYPE_CHECKING:
    from .api import IdokepApiClient
    from .coordinator import IdokepDataUpdateCoordinator
    from .stations import IdokepStationCoordinator


@dataclass(slots=True)
class IdokepData:
    """Runtime data for an Időkép config entry."""

    client: IdokepApiClient
    coordinator: IdokepDataUpdateCoordinator
    stations: dict[str, IdokepStationCoordinator]


type IdokepConfigEntry = ConfigEntry[IdokepData]
