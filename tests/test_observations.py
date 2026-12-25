"""Tests for the observations of the Időkép map."""

from __future__ import annotations

import asyncio
import datetime as dt
import json
from collections.abc import Callable
from unittest.mock import AsyncMock

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.idokep.api import (
    IdokepApiClientCommunicationError,
    IdokepApiClientRateLimitError,
)
from custom_components.idokep.observations import async_get_observation_coordinator

from .helpers import entity_id

BUDAPEST = "geo_location.idokep_budapest_xii_ker_krisztinavaros"
SZOLNOK = "geo_location.idokep_szolnok"


@pytest.fixture
async def setup(
    hass: HomeAssistant, setup_integration: Callable
) -> Callable[[], object]:
    """Set up the integration with the home in Budapest."""
    hass.config.latitude, hass.config.longitude = 47.4979, 19.0402

    async def _setup() -> MockConfigEntry:
        entry = await setup_integration()
        await hass.async_block_till_done(wait_background_tasks=True)
        return entry

    return _setup


async def _refresh(hass: HomeAssistant) -> None:
    await async_get_observation_coordinator(hass).async_refresh()
    await hass.async_block_till_done()


async def test_nearby_observations(
    hass: HomeAssistant, setup: Callable, observations: AsyncMock
) -> None:
    """Only the default area is shown, without the name of the observers."""
    await setup()
    assert hass.states.async_entity_ids("geo_location") == [BUDAPEST]
    state = hass.states.get(BUDAPEST)
    assert state.state == "0.8"
    assert state.attributes["source"] == "idokep_budapest"
    assert state.attributes["description"] == "gyengén felhős"
    assert state.name == "Budapest XII.ker - Krisztinaváros: gyengén felhős, 17:06"
    assert "alma" not in repr(state)

    nearest = hass.states.get(entity_id(hass, "sensor", "nearest_observation"))
    assert nearest.state == "partlycloudy"
    assert nearest.attributes["place"] == "Budapest XII.ker - Krisztinaváros"
    assert nearest.attributes["distance"] == 0.8
    observations.assert_awaited_once()


async def test_observations_change(
    hass: HomeAssistant, setup: Callable, observations: AsyncMock
) -> None:
    """Observers are updated in place, removed when gone and hidden in an outage."""
    await setup()
    nearest = entity_id(hass, "sensor", "nearest_observation")
    items = json.loads(observations.return_value)
    items[0]["tip"] = items[0]["tip"].replace("gyengén felhős", "köd")
    observations.return_value = json.dumps(items).encode()
    await _refresh(hass)
    assert hass.states.get(BUDAPEST).attributes["description"] == "köd"
    assert hass.states.get(nearest).state == "fog"

    observations.side_effect = IdokepApiClientCommunicationError("down")
    await _refresh(hass)
    assert hass.states.get(BUDAPEST).state == STATE_UNAVAILABLE
    assert hass.states.get(nearest).state == STATE_UNAVAILABLE

    observations.side_effect = None
    observations.return_value = json.dumps(items[2:]).encode()
    await _refresh(hass)
    assert hass.states.async_entity_ids("geo_location") == []
    assert hass.states.get(nearest).state == STATE_UNKNOWN


async def test_new_observations_appear_within_minutes(
    hass: HomeAssistant,
    setup: Callable,
    observations: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The map follows Időkép's own, which changes all the time."""
    content = observations.return_value
    observations.return_value = b"[]"
    await setup()
    assert hass.states.async_entity_ids("geo_location") == []

    observations.return_value = content
    freezer.tick(dt.timedelta(minutes=5, seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.async_entity_ids("geo_location") == [BUDAPEST]


async def test_outage_at_startup(
    hass: HomeAssistant, setup: Callable, observations: AsyncMock
) -> None:
    """The rest of the integration works without the map data."""
    observations.side_effect = IdokepApiClientRateLimitError(60)
    await setup()
    assert hass.states.async_entity_ids("geo_location") == []
    assert hass.states.get("weather.idokep_budapest").state == "cloudy"


async def test_old_observations_disappear(
    hass: HomeAssistant, setup: Callable, freezer: FrozenDateTimeFactory
) -> None:
    """A file that is no longer updated does not pass for current weather."""
    await setup()
    freezer.tick(dt.timedelta(hours=3))
    await _refresh(hass)
    assert hass.states.async_entity_ids("geo_location") == []


async def test_slow_download_does_not_block_startup(
    hass: HomeAssistant, setup_integration: Callable, observations: AsyncMock
) -> None:
    """Home Assistant does not wait for the map, nor does an unload stop it."""
    release = asyncio.Event()
    content = observations.return_value

    async def download(*_: object) -> bytes:
        await release.wait()
        return content

    observations.side_effect = download
    entry = await setup_integration()
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = async_get_observation_coordinator(hass)
    assert coordinator.data
    assert hass.states.async_entity_ids("geo_location") == []


async def test_no_entity_is_added_while_unloading(
    hass: HomeAssistant, setup: Callable, observations: AsyncMock
) -> None:
    """A refresh that ends during the unload leaves nothing behind."""
    content = observations.return_value
    observations.return_value = b"[]"
    entry = await setup()
    observations.return_value = content
    entry.mock_state(hass, ConfigEntryState.UNLOAD_IN_PROGRESS)
    await _refresh(hass)
    assert hass.states.async_entity_ids("geo_location") == []
    entry.mock_state(hass, ConfigEntryState.LOADED)


async def test_options_flow(hass: HomeAssistant, setup: Callable) -> None:
    """The area can be moved and resized, and the entities follow it."""
    entry = await setup()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM

    area = {"latitude": 47.18, "longitude": 20.2, "radius": 30000.0}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"area": area}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options == area
    assert hass.states.async_entity_ids("geo_location") == [SZOLNOK]
    assert hass.states.get(SZOLNOK).attributes["temperature"] == 4.8
    assert hass.states.get(SZOLNOK).name == "Szolnok: borult, 4,8 °C, 17:06"
