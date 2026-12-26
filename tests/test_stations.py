"""Tests for the weather stations."""

from __future__ import annotations

import asyncio
import datetime as dt
import json
from collections.abc import Callable, Generator
from types import MappingProxyType
from unittest.mock import AsyncMock, patch

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntryState,
    ConfigSubentry,
    ConfigSubentryData,
)
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.idokep.api import (
    IdokepApiClientCommunicationError,
    IdokepApiClientRateLimitError,
)
from custom_components.idokep.const import DOMAIN, STATION_UPDATE_INTERVAL
from custom_components.idokep.observations import async_get_observation_coordinator
from custom_components.idokep.parser import (
    STATION_FIELDS,
    IdokepParseError,
    IdokepStationNotFoundError,
    parse_station,
)
from custom_components.idokep.stations import (
    IdokepStationCoordinator,
    create_station_coordinators,
    station_user,
)

from .conftest import ENTRY_ID, FROZEN_TIME

NOW = dt.datetime.fromisoformat(FROZEN_TIME)
SUBENTRY_ID = "01TESTSTATION"
RECORD = {
    "hom": 1.46,
    "p": 1032.45,
    "szelirany": 130,
    "szelero": 2.5,
    "szellokes": 5,
    "rh": 90.9,
    "csap1": 0,
    "csap24": 0.45,
}


def _record(minutes_ago: float = 1, **values: object) -> dict[str, object]:
    timestamp = int((NOW - dt.timedelta(minutes=minutes_ago)).timestamp())
    return {"timestamp": timestamp, **values}


def _station(*records: object, **values: object) -> str:
    return json.dumps(
        {"id": "159260", "helyseg": "Csesztreg", "data": list(records), **values}
    )


@pytest.fixture
def station_api() -> Generator[AsyncMock]:
    """Serve one station (the return value or an error can be set per test)."""
    with patch(
        "custom_components.idokep.stations.async_get_station",
        AsyncMock(return_value=_station(_record(**RECORD))),
    ) as mock:
        yield mock


@pytest.fixture
def config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Return a Budapest entry with a station."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Budapest",
        unique_id="budapest",
        entry_id=ENTRY_ID,
        data={"location": "Budapest"},
        subentries_data=[
            ConfigSubentryData(
                subentry_id=SUBENTRY_ID,
                subentry_type="station",
                title="Csesztreg (vorylacu)",
                unique_id="159260",
                data={"user": "vorylacu"},
            )
        ],
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def setup(
    hass: HomeAssistant, setup_integration: Callable, station_api: AsyncMock
) -> Callable[[], object]:
    """Set up the integration and wait for the first measurements."""

    async def _setup() -> MockConfigEntry:
        entry = await setup_integration()
        await hass.async_block_till_done(wait_background_tasks=True)
        return entry

    return _setup


def _coordinator(entry: MockConfigEntry) -> IdokepStationCoordinator:
    return entry.runtime_data.stations[SUBENTRY_ID]


def _state(hass: HomeAssistant, key: str) -> str | None:
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{SUBENTRY_ID}_{key}"
    )
    return hass.states.get(entity_id).state if entity_id else None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (" vorylacu ", "vorylacu"),
        ("https://www.idokep.hu/automata/vorylacu", "vorylacu"),
        ("https://www.idokep.hu/automata/b%C3%A9la/", "béla"),
        ("https://www.idokep.hu/automata/vorylacu?a=b/c#t", "vorylacu"),
        ("a%20b", "a%20b"),
        ("", ""),
        ("/", ""),
    ],
)
def test_station_user(text: str, expected: str) -> None:
    """A copied address works as well as the name."""
    assert station_user(text) == expected


def test_parse_station() -> None:
    """The newest value of each field is used, whatever the order."""
    station = parse_station(
        _station(
            _record(2, hom=2.0),
            _record(30, **RECORD),
            _record(5, hom=9.0, rh=80),
        ),
        NOW,
    )
    assert station["station_id"] == "159260"
    assert station["place"] == "Csesztreg"
    assert station["measured_at"] == NOW - dt.timedelta(minutes=2)
    assert set(station["measurements"]) == {
        name for name, _, _ in STATION_FIELDS.values()
    }
    assert station["measurements"]["temperature"] == 2.0
    assert station["measurements"]["humidity"] == 80
    assert station["measurements"]["precipitation_intensity"] == 0
    assert station["times"]["temperature"] == NOW - dt.timedelta(minutes=2)
    assert station["times"]["humidity"] == NOW - dt.timedelta(minutes=5)


@pytest.mark.parametrize(("minutes", "fresh"), [(60, True), (61, False)])
def test_parse_station_offline(minutes: int, *, fresh: bool) -> None:
    """Old values are dropped, but the time of the last record is kept."""
    station = parse_station(_station(_record(minutes, hom=1)), NOW)
    assert bool(station["measurements"]) is fresh
    assert station["measured_at"] == NOW - dt.timedelta(minutes=minutes)


@pytest.mark.parametrize(
    "value",
    [None, "1", True, float("nan"), float("inf"), -999, 60.1, 10**400],
)
def test_parse_station_ignores_implausible_values(value: object) -> None:
    """A broken value does not replace the last good one."""
    station = parse_station(_station(_record(5, hom=3), _record(1, hom=value)), NOW)
    assert station["measurements"] == {"temperature": 3}


@pytest.mark.parametrize(
    "record",
    [
        "x",
        None,
        {"hom": 1},
        {"timestamp": None, "hom": 1},
        {"timestamp": "ma", "hom": 1},
        {"timestamp": 10**20, "hom": 1},
        _record(-11, hom=1),
    ],
)
def test_parse_station_ignores_undated_records(record: object) -> None:
    """Records without a believable time are not used."""
    station = parse_station(_station(record), NOW)
    assert station["measurements"] == {}
    assert station["measured_at"] is None


def test_parse_station_tolerates_a_fast_clock_and_text_timestamps() -> None:
    """The clock of the stations is not always exact."""
    record = _record(-5, hom=1)
    record["timestamp"] = str(record["timestamp"])
    station = parse_station(_station(record, id=7, helyseg=None), NOW)
    assert station["measurements"] == {"temperature": 1}
    assert (station["station_id"], station["place"]) == ("7", "")


@pytest.mark.parametrize(
    ("content", "error"),
    [
        (_station(id=""), IdokepStationNotFoundError),
        (_station(id=None), IdokepStationNotFoundError),
        (_station(data=None), IdokepParseError),
        ("<html>", IdokepParseError),
    ],
)
def test_parse_station_invalid(content: str, error: type[Exception]) -> None:
    """Unknown users and unreadable responses are errors."""
    with pytest.raises(error):
        parse_station(content, NOW)


async def test_station_sensors(
    hass: HomeAssistant, setup: Callable, device_registry: dr.DeviceRegistry
) -> None:
    """The station is a device of its own with a sensor per value."""
    entry = await setup()
    expected = {
        "temperature": ("1.46", "°C"),
        "pressure": ("1032.45", "hPa"),
        "wind_bearing": ("130", "°"),
        "wind_speed": ("9.0", "km/h"),
        "wind_gust": ("18.0", "km/h"),
        "humidity": ("90.9", "%"),
        "precipitation_intensity": ("0", "mm/h"),
        "precipitation_24h": ("0.45", "mm"),
    }
    registry = er.async_get(hass)
    for key, (value, unit) in expected.items():
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{SUBENTRY_ID}_{key}"
        )
        state = hass.states.get(entity_id)
        assert (state.state, state.attributes["unit_of_measurement"]) == (value, unit)
        assert registry.async_get(entity_id).config_subentry_id == SUBENTRY_ID
    assert _state(hass, "measured_at") == "2026-12-18T16:29:00+00:00"
    assert hass.states.get("sensor.idokep_csesztreg_vorylacu_temperature")

    device = next(
        device
        for device in dr.async_entries_for_config_entry(device_registry, ENTRY_ID)
        if (DOMAIN, SUBENTRY_ID) in device.identifiers
    )
    assert device.name == "Időkép Csesztreg (vorylacu)"
    assert device.configuration_url == "https://www.idokep.hu/automata/vorylacu"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_only_measured_values_have_a_sensor(
    hass: HomeAssistant, setup: Callable, station_api: AsyncMock
) -> None:
    """Sensors appear when the station first sends the value."""
    station_api.return_value = _station(_record(hom=1))
    entry = await setup()
    assert _state(hass, "temperature") == "1"
    assert _state(hass, "humidity") is None

    station_api.return_value = _station(_record(rh=50))
    await _coordinator(entry).async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "temperature") == STATE_UNAVAILABLE
    assert _state(hass, "humidity") == "50"


async def test_station_goes_offline(
    hass: HomeAssistant, setup: Callable, freezer: FrozenDateTimeFactory
) -> None:
    """The last measurement time stays visible, the old values do not."""
    entry = await setup()
    freezer.tick(dt.timedelta(hours=2))
    await _coordinator(entry).async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "temperature") == STATE_UNAVAILABLE
    assert _state(hass, "measured_at") == "2026-12-18T16:29:00+00:00"


@pytest.mark.parametrize(
    "response",
    [
        IdokepApiClientCommunicationError("down"),
        IdokepApiClientRateLimitError(1200),
        "<html>",
        _station(id=""),
        _station(_record(hom=30), id="999"),
    ],
    ids=["down", "rate_limited", "unreadable", "gone", "another_station"],
)
async def test_station_failure_and_recovery(
    hass: HomeAssistant,
    setup: Callable,
    station_api: AsyncMock,
    response: str | Exception,
) -> None:
    """A failing station does not affect the location, even at startup."""
    good = station_api.return_value
    if isinstance(response, Exception):
        station_api.side_effect = response
    else:
        station_api.return_value = response
    entry = await setup()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("weather.idokep_budapest").state == "cloudy"
    assert _state(hass, "temperature") is None
    assert _state(hass, "measured_at") == STATE_UNAVAILABLE
    retry_after = getattr(response, "retry_after", None)
    assert _coordinator(entry).last_exception.retry_after == retry_after

    station_api.side_effect = None
    station_api.return_value = good
    await _coordinator(entry).async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "temperature") == "1.46"
    assert _coordinator(entry).update_interval == STATION_UPDATE_INTERVAL


@pytest.mark.parametrize("fails_first", [False, True])
async def test_station_is_polled_until_unloaded(
    hass: HomeAssistant,
    setup: Callable,
    station_api: AsyncMock,
    freezer: FrozenDateTimeFactory,
    *,
    fails_first: bool,
) -> None:
    """The timer runs even after a failed first download, and stops at unload."""
    if fails_first:
        station_api.side_effect = IdokepApiClientCommunicationError("down")
    entry = await setup()
    station_api.side_effect = None
    station_api.reset_mock()

    async def next_poll() -> None:
        freezer.tick(STATION_UPDATE_INTERVAL + dt.timedelta(seconds=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    await next_poll()
    station_api.assert_awaited_once()
    assert _state(hass, "temperature") == "1.46"

    assert await hass.config_entries.async_unload(entry.entry_id)
    station_api.reset_mock()
    await next_poll()
    station_api.assert_not_called()


async def test_unload_during_the_first_download(
    hass: HomeAssistant,
    setup_integration: Callable,
    station_api: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A slow station neither delays the setup nor survives the entry."""

    async def hang(*_: object) -> None:
        await asyncio.Event().wait()

    station_api.side_effect = hang
    entry = await setup_integration()
    assert entry.state is ConfigEntryState.LOADED
    station_api.assert_called_once()

    assert await hass.config_entries.async_unload(entry.entry_id)
    freezer.tick(STATION_UPDATE_INTERVAL * 2)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    station_api.assert_called_once()


async def test_diagnostics_do_not_name_the_station(
    hass: HomeAssistant, hass_client: ClientSessionGenerator, setup: Callable
) -> None:
    """The user name and the place are private."""
    entry = await setup()
    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert result["stations"][0]["last_update_success"] is True
    assert "temperature" in result["stations"][0]["measurements"]
    assert "vorylacu" not in repr(result)
    assert "Csesztreg" not in repr(result)


async def _start_flow(hass: HomeAssistant, user: str) -> dict:
    result = await hass.config_entries.subentries.async_init(
        (ENTRY_ID, "station"), context={"source": "user"}
    )
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"user": user}
    )


@pytest.mark.parametrize(
    ("place", "title"), [("Juta", "Juta (tibi)"), ("", "tibi")], ids=["place", "none"]
)
async def test_add_and_remove_station(
    hass: HomeAssistant,
    setup: Callable,
    station_api: AsyncMock,
    place: str,
    title: str,
) -> None:
    """A new station is loaded at once and removed with all its entities."""
    entry = await setup()
    first = station_api.return_value
    second = _station(_record(hom=4), id="7", helyseg=place)
    station_api.side_effect = lambda _session, user: second if user == "tibi" else first
    result = await _start_flow(hass, "https://www.idokep.hu/automata/tibi")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)

    added = next(s for s in entry.subentries.values() if s.unique_id == "7")
    assert added.title == title
    assert dict(added.data) == {"user": "tibi"}
    registry = er.async_get(hass)
    unique_id = f"{added.subentry_id}_temperature"
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
    assert hass.states.get(entity_id).state == "4"
    assert _state(hass, "temperature") == "1.46"

    hass.config_entries.async_remove_subentry(entry, added.subentry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert set(entry.runtime_data.stations) == {SUBENTRY_ID}
    assert hass.states.get(entity_id) is None
    assert registry.async_get_entity_id("sensor", DOMAIN, unique_id) is None


async def test_other_changes_do_not_reload(
    hass: HomeAssistant, setup: Callable
) -> None:
    """Only adding or removing a station reloads the entry."""
    entry = await setup()
    runtime_data = entry.runtime_data
    hass.config_entries.async_update_entry(entry, title="Főváros")
    await hass.async_block_till_done()
    assert entry.runtime_data is runtime_data


async def test_renamed_station(
    hass: HomeAssistant, setup: Callable, device_registry: dr.DeviceRegistry
) -> None:
    """The device takes over the new title at once."""
    entry = await setup()
    hass.config_entries.async_update_subentry(
        entry, entry.subentries[SUBENTRY_ID], title="Kert"
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    names = {
        device.name
        for device in dr.async_entries_for_config_entry(device_registry, ENTRY_ID)
    }
    assert names == {"Időkép Budapest", "Időkép Kert"}


async def test_station_removed_during_setup(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_get_page: AsyncMock,
    station_api: AsyncMock,
) -> None:
    """A change that arrives while the entry is being set up is not lost."""

    def create(*args: object) -> dict:
        stations = create_station_coordinators(*args)
        if config_entry.subentries:
            hass.config_entries.async_remove_subentry(config_entry, SUBENTRY_ID)
        return stations

    with patch("custom_components.idokep.create_station_coordinators", create):
        await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.runtime_data.stations == {}
    await async_get_observation_coordinator(hass).async_shutdown()


async def test_station_already_added(hass: HomeAssistant, setup: Callable) -> None:
    """The same station can't be added twice, even by another spelling."""
    await setup()
    result = await _start_flow(hass, "VORYLACU")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("response", "errors"),
    [
        (IdokepApiClientCommunicationError("down"), {"base": "cannot_connect"}),
        (RuntimeError("bug"), {"base": "unknown"}),
        ("<html>", {"base": "cannot_read_data"}),
        (_station(id=""), {"user": "station_not_found"}),
    ],
    ids=["down", "bug", "unreadable", "not_found"],
)
async def test_flow_errors_and_retry(
    hass: HomeAssistant,
    setup: Callable,
    station_api: AsyncMock,
    response: str | Exception,
    errors: dict[str, str],
) -> None:
    """Every error is shown and the form can be sent again."""
    entry = await setup()
    station_api.side_effect = [response]
    result = await _start_flow(hass, "tibi")
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors

    station_api.side_effect = None
    station_api.return_value = _station(_record(hom=4), id="7", helyseg="Juta")
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"user": "tibi"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(entry.runtime_data.stations) == 2


SECOND_ID = "01SECONDSTATION"
THIRD_ID = "01THIRDSTATION"


@pytest.fixture
def stations(
    config_entry: MockConfigEntry, station_api: AsyncMock, hass: HomeAssistant
) -> dict[str, str | Exception]:
    """Add a second station; the responses of both can be set by user name."""
    hass.config_entries.async_add_subentry(
        config_entry,
        ConfigSubentry(
            subentry_id=SECOND_ID,
            subentry_type="station",
            title="Juta (tibi)",
            unique_id="7",
            data=MappingProxyType({"user": "tibi"}),
        ),
    )
    responses: dict[str, str | Exception] = {
        "vorylacu": station_api.return_value,
        "tibi": _station(_record(hom=4, rh=50), id="7", helyseg="Juta"),
    }

    def serve(_session: object, user: str) -> str:
        response = responses[user]
        if isinstance(response, Exception):
            raise response
        return response

    station_api.side_effect = serve
    return responses


def _measured(hass: HomeAssistant, key: str) -> tuple[str, str | None] | None:
    """Return the value of a common sensor and the station it comes from."""
    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{ENTRY_ID}_measured_{key}"
    )
    if entity_id is None:
        return None
    state = hass.states.get(entity_id)
    return state.state, state.attributes.get("station")


async def _refresh(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    for station in entry.runtime_data.stations.values():
        await station.async_refresh()
    await hass.async_block_till_done()


async def _reorder(
    hass: HomeAssistant, entry: MockConfigEntry, subentry_id: str, **order: int
) -> None:
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "station"),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": subentry_id},
    )
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], order
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_measured_sensors(
    hass: HomeAssistant,
    setup: Callable,
    stations: dict[str, str | Exception],
    device_registry: dr.DeviceRegistry,
) -> None:
    """The common sensors belong to the location and use the first station."""
    await setup()
    for key, value in {
        "temperature": "1.46",
        "pressure": "1032.45",
        "humidity": "90.9",
        "wind_bearing": "130",
        "wind_speed": "9.0",
        "wind_gust": "18.0",
        "precipitation_intensity": "0",
        "precipitation_24h": "0.45",
    }.items():
        assert _measured(hass, key) == (value, "Csesztreg (vorylacu)")
    entity = er.async_get(hass).async_get("sensor.idokep_budapest_measured_temperature")
    assert entity.config_subentry_id is None
    device = device_registry.async_get(entity.device_id)
    assert (DOMAIN, ENTRY_ID) in device.identifiers


@pytest.mark.parametrize(
    "failure",
    [_station(_record(61, **RECORD)), _station()],
    ids=["old", "empty"],
)
async def test_measured_sensors_switch_and_return(
    hass: HomeAssistant,
    setup: Callable,
    stations: dict[str, str | Exception],
    failure: str | Exception,
) -> None:
    """The next station steps in while the first one has no fresh data."""
    entry = await setup()
    working = stations["vorylacu"]
    stations["vorylacu"] = failure
    await _refresh(hass, entry)
    assert _measured(hass, "temperature") == ("4", "Juta (tibi)")
    assert _measured(hass, "humidity") == ("50", "Juta (tibi)")
    # The other station does not measure it.
    assert _measured(hass, "pressure") == (STATE_UNAVAILABLE, None)

    stations["vorylacu"] = working
    await _refresh(hass, entry)
    assert _measured(hass, "temperature") == ("1.46", "Csesztreg (vorylacu)")
    assert _measured(hass, "pressure") == ("1032.45", "Csesztreg (vorylacu)")


async def test_failed_download_switches_after_an_hour(
    hass: HomeAssistant,
    setup: Callable,
    stations: dict[str, str | Exception],
    freezer: FrozenDateTimeFactory,
) -> None:
    """A single failure is no reason to switch, only an old value is."""
    entry = await setup()
    stations["vorylacu"] = IdokepApiClientCommunicationError("down")
    freezer.tick(dt.timedelta(minutes=50))
    stations["tibi"] = _station(_record(-49, hom=5), id="7")
    await _refresh(hass, entry)
    assert _state(hass, "temperature") == STATE_UNAVAILABLE
    assert _measured(hass, "temperature") == ("1.46", "Csesztreg (vorylacu)")

    freezer.tick(dt.timedelta(minutes=10))
    stations["tibi"] = _station(_record(-59, hom=6), id="7")
    await _refresh(hass, entry)
    assert _measured(hass, "temperature") == ("6", "Juta (tibi)")


async def test_measured_values_expire_without_answers(
    hass: HomeAssistant,
    setup: Callable,
    stations: dict[str, str | Exception],
    freezer: FrozenDateTimeFactory,
) -> None:
    """Old values disappear although a repeated failure is not announced."""
    await setup()
    for user in stations:
        stations[user] = IdokepApiClientCommunicationError("down")
    for expected in ["1.46"] * 5 + [STATE_UNAVAILABLE]:
        freezer.tick(STATION_UPDATE_INTERVAL + dt.timedelta(seconds=30))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert _measured(hass, "temperature")[0] == expected


@pytest.mark.parametrize("works", [True, False])
async def test_start_waits_for_the_first_station(
    hass: HomeAssistant,
    setup_integration: Callable,
    station_api: AsyncMock,
    stations: dict[str, str | Exception],
    *,
    works: bool,
) -> None:
    """The faster second station is not shown before the first one is known."""
    answered = asyncio.Event()
    serve = station_api.side_effect
    if not works:
        stations["vorylacu"] = IdokepApiClientCommunicationError("down")

    async def slow(session: object, user: str) -> str:
        if user == "vorylacu":
            await answered.wait()
        return serve(session, user)

    station_api.side_effect = slow
    await setup_integration()
    for _ in range(20):
        await asyncio.sleep(0)
    await hass.async_block_till_done()
    assert _measured(hass, "temperature") is None

    answered.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _measured(hass, "temperature") == (
        ("1.46", "Csesztreg (vorylacu)") if works else ("4", "Juta (tibi)")
    )


async def test_measured_values_are_chosen_one_by_one(
    hass: HomeAssistant, setup: Callable, stations: dict[str, str | Exception]
) -> None:
    """A value the first station does not measure comes from the next one."""
    stations["vorylacu"] = _station(_record(hom=0))
    entry = await setup()
    assert _measured(hass, "temperature") == ("0", "Csesztreg (vorylacu)")
    assert _measured(hass, "humidity") == ("50", "Juta (tibi)")
    assert _measured(hass, "wind_gust") is None

    stations["tibi"] = _station(_record(szellokes=5), id="7")
    await _refresh(hass, entry)
    assert _measured(hass, "wind_gust") == ("18.0", "Juta (tibi)")


async def test_single_station_has_no_measured_sensors(
    hass: HomeAssistant, setup: Callable, stations: dict[str, str | Exception]
) -> None:
    """The common sensors are removed when only one station is left."""
    entry = await setup()
    assert _measured(hass, "temperature")
    hass.config_entries.async_remove_subentry(entry, SECOND_ID)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _measured(hass, "temperature") is None
    assert _state(hass, "temperature") == "1.46"


async def test_station_order(
    hass: HomeAssistant, setup: Callable, stations: dict[str, str | Exception]
) -> None:
    """The number is the position; the others keep the order of adding."""
    stations["third"] = _station(_record(hom=-3), id="8")
    entry = await setup()
    hass.config_entries.async_add_subentry(
        entry,
        ConfigSubentry(
            subentry_id=THIRD_ID,
            subentry_type="station",
            title="Third",
            unique_id="8",
            data=MappingProxyType({"user": "third"}),
        ),
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert list(entry.runtime_data.stations) == [SUBENTRY_ID, SECOND_ID, THIRD_ID]

    await _reorder(hass, entry, SECOND_ID, priority=9)
    assert list(entry.runtime_data.stations) == [SUBENTRY_ID, THIRD_ID, SECOND_ID]

    await _reorder(hass, entry, THIRD_ID, priority=1)
    assert list(entry.runtime_data.stations) == [THIRD_ID, SUBENTRY_ID, SECOND_ID]
    assert _measured(hass, "temperature") == ("-3", "Third")

    await _reorder(hass, entry, SECOND_ID, priority=1)
    assert dict(entry.subentries[SECOND_ID].data) == {"user": "tibi", "priority": 1}
    # The same position twice: the one added first stays ahead.
    assert list(entry.runtime_data.stations) == [SECOND_ID, THIRD_ID, SUBENTRY_ID]
    assert _measured(hass, "temperature") == ("4", "Juta (tibi)")

    await _reorder(hass, entry, THIRD_ID, priority=3)
    assert list(entry.runtime_data.stations) == [SECOND_ID, SUBENTRY_ID, THIRD_ID]

    await _reorder(hass, entry, SECOND_ID)
    assert dict(entry.subentries[SECOND_ID].data) == {"user": "tibi"}
    assert list(entry.runtime_data.stations) == [SUBENTRY_ID, SECOND_ID, THIRD_ID]
