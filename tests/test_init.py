"""Tests for setup, unload and migrations."""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.idokep.api import IdokepApiClientCommunicationError, Page
from custom_components.idokep.const import (
    DOMAIN,
    SUCCESSOR_GUIDE_URL,
    SUCCESSOR_HACS_URL,
    SUCCESSOR_ISSUE_ID,
)
from custom_components.idokep.coordinator import location_issue_id

from .conftest import ENTRY_ID, load_fixture


async def test_setup_and_unload(
    hass: HomeAssistant,
    setup_integration: Callable,
    mock_get_page: AsyncMock,
) -> None:
    """The entry loads with three requests and unloads cleanly."""
    entry: MockConfigEntry = await setup_integration()

    assert entry.state is ConfigEntryState.LOADED
    assert mock_get_page.await_count == 5
    assert entry.runtime_data.coordinator.data["temperature"] == 7
    assert hass.states.get("switch.integration_switch") is None

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


@pytest.mark.parametrize(
    "error",
    [IdokepApiClientCommunicationError("down"), None],
    ids=["unreachable", "unparsable"],
)
async def test_setup_retry_when_current_page_fails(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_get_page: AsyncMock,
    pages: dict,
    error: Exception | None,
) -> None:
    """A failing first refresh results in ConfigEntryNotReady (retry)."""
    pages[Page.CURRENT] = error or "<html>maintenance</html>"

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_with_failed_forecast_pages(
    hass: HomeAssistant,
    setup_integration: Callable,
    pages: dict,
) -> None:
    """Forecast pages are optional: the entry loads without them."""
    pages[Page.HOURLY] = IdokepApiClientCommunicationError("down")
    pages[Page.DAILY] = "<html></html>"

    entry: MockConfigEntry = await setup_integration()

    assert entry.state is ConfigEntryState.LOADED
    data = entry.runtime_data.coordinator.data
    assert "hourly_forecast" not in data
    assert "daily_forecast" not in data


async def test_weather_unique_id_migrated_after_location_change(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    setup_integration: Callable,
    config_entry: MockConfigEntry,
) -> None:
    """A weather entity created for an old location keeps its entity_id."""
    old = entity_registry.async_get_or_create(
        "weather",
        DOMAIN,
        f"{ENTRY_ID}_weather_gyor",
        config_entry=config_entry,
        suggested_object_id="my_weather",
    )

    await setup_integration()

    migrated = entity_registry.async_get(old.entity_id)
    assert migrated is not None
    assert migrated.unique_id == f"{ENTRY_ID}_weather_budapest"
    assert hass.states.get("weather.my_weather") is not None


@pytest.mark.parametrize(
    "duplicate_configured", [False, True], ids=["migrated", "taken"]
)
async def test_district_entry_unique_id_migrated(
    hass: HomeAssistant,
    setup_integration: Callable,
    config_entry: MockConfigEntry,
    pages: dict,
    *,
    duplicate_configured: bool,
) -> None:
    """A district saved as an alias of Budapest loads with its own unique ID."""
    hass.config_entries.async_update_entry(
        config_entry, data={"location": "Budapest XI. kerület"}
    )
    if duplicate_configured:
        MockConfigEntry(
            domain=DOMAIN,
            unique_id="budapest-xi-ker",
            disabled_by=ConfigEntryDisabler.USER,
        ).add_to_hass(hass)
    pages[Page.CURRENT] = load_fixture("current_budapest.html").replace(
        "<title>Budapest", "<title>Budapest XI. ker"
    )

    await setup_integration()

    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.unique_id == (
        "budapest" if duplicate_configured else "budapest-xi-ker"
    )
    assert config_entry.data == {"location": "Budapest XI. kerület"}


async def test_legacy_weather_device_removed(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    setup_integration: Callable,
    config_entry: MockConfigEntry,
) -> None:
    """The per-location device of older versions is removed once empty."""
    legacy = device_registry.async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={(DOMAIN, f"{ENTRY_ID}_budapest")},
        name="Időkép Budapest",
    )
    weather = entity_registry.async_get_or_create(
        "weather",
        DOMAIN,
        f"{ENTRY_ID}_weather_budapest",
        config_entry=config_entry,
        device_id=legacy.id,
    )

    await setup_integration()

    assert device_registry.async_get(legacy.id) is None
    main = device_registry.async_get(
        entity_registry.async_get(weather.entity_id).device_id
    )
    assert main is not None
    assert main.identifiers == {(DOMAIN, ENTRY_ID)}


async def test_entity_ids_contain_the_location(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    setup_integration: Callable,
    mock_get_page: AsyncMock,
    pages: dict,
) -> None:
    """Entities of several locations differ in the location, not in a number."""
    hass.config.language = "hu"
    await setup_integration()
    pages[Page.CURRENT] = load_fixture("current_budapest.html").replace(
        "<title>Budapest", "<title>Nyíregyháza"
    )
    other = MockConfigEntry(domain=DOMAIN, data={"location": "Nyíregyháza"})
    other.add_to_hass(hass)
    assert await hass.config_entries.async_setup(other.entry_id)
    await hass.async_block_till_done()

    for entry_id, location in ((ENTRY_ID, "budapest"), (other.entry_id, "nyiregyhaza")):
        entity_ids = {
            entity.entity_id
            for entity in er.async_entries_for_config_entry(entity_registry, entry_id)
        }
        assert {
            f"weather.idokep_{location}",
            f"sensor.idokep_{location}_homerseklet",
            f"binary_sensor.idokep_{location}_elerhetoseg",
            f"camera.idokep_{location}_radarkep",
        } <= entity_ids
        assert all(
            entity_id.split(".")[1].startswith(f"idokep_{location}")
            and not entity_id.endswith("_2")
            for entity_id in entity_ids
        )


async def test_existing_entity_ids_are_kept(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    setup_integration: Callable,
    config_entry: MockConfigEntry,
) -> None:
    """Only the user changes existing IDs, with "Recreate entity IDs"."""
    device = device_registry.async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={(DOMAIN, ENTRY_ID)},
        name="Időkép",
    )
    old = entity_registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{ENTRY_ID}_temperature",
        config_entry=config_entry,
        device_id=device.id,
        has_entity_name=True,
        object_id_base="Temperature",
        original_name="Temperature",
    )
    assert old.entity_id == "sensor.idokep_temperature"

    await setup_integration()

    kept = entity_registry.async_get(old.entity_id)
    assert kept is not None
    assert hass.states.get(old.entity_id).state == "7"
    assert device_registry.async_get(device.id).name == "Időkép Budapest"
    assert (
        entity_registry.async_regenerate_entity_id(kept)
        == "sensor.idokep_budapest_temperature"
    )


async def test_reconfigured_location_renames_only_the_device(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    setup_integration: Callable,
    pages: dict,
) -> None:
    """The device follows the new location, the entity IDs stay."""
    entry: MockConfigEntry = await setup_integration()
    before = {
        entity.id: entity.entity_id
        for entity in er.async_entries_for_config_entry(entity_registry, ENTRY_ID)
    }
    pages[Page.CURRENT] = load_fixture("current_budapest.html").replace(
        "<title>Budapest", "<title>Szeged"
    )
    hass.config_entries.async_update_entry(entry, data={"location": "Szeged"})
    assert await hass.config_entries.async_reload(ENTRY_ID)
    await hass.async_block_till_done()

    [device] = dr.async_entries_for_config_entry(device_registry, ENTRY_ID)
    assert device.name == "Időkép Szeged"
    assert before == {
        entity.id: entity.entity_id
        for entity in er.async_entries_for_config_entry(entity_registry, ENTRY_ID)
    }


async def test_remove_entry_deletes_issues(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    setup_integration: Callable,
) -> None:
    """Removing the entry removes its repair issues."""
    entry: MockConfigEntry = await setup_integration()
    for issue_id, key in (
        (f"parse_error_{ENTRY_ID}", "parse_error"),
        (location_issue_id(ENTRY_ID), "location_not_found"),
    ):
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
        )

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert not [i for i in issue_registry.issues if i[0] == DOMAIN]


async def test_successor_is_announced(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    setup_integration: Callable,
) -> None:
    """A repair issue explains the move to the new integration."""
    await setup_integration()

    issue = issue_registry.async_get_issue(DOMAIN, SUCCESSOR_ISSUE_ID)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.WARNING
    assert not issue.is_fixable
    assert issue.learn_more_url == SUCCESSOR_GUIDE_URL
    assert issue.translation_placeholders == {"hacs_url": SUCCESSOR_HACS_URL}


async def test_successor_is_announced_while_idokep_is_down(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    config_entry: MockConfigEntry,
    pages: dict,
) -> None:
    """The notice does not depend on the website."""
    pages[Page.CURRENT] = IdokepApiClientCommunicationError("down")

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert issue_registry.async_get_issue(DOMAIN, SUCCESSOR_ISSUE_ID)


async def test_ignored_successor_notice_stays_ignored(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    setup_integration: Callable,
) -> None:
    """A reload does not bring back a notice that the user ignored."""
    entry: MockConfigEntry = await setup_integration()
    ir.async_ignore_issue(hass, DOMAIN, SUCCESSOR_ISSUE_ID, ignore=True)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    issue = issue_registry.async_get_issue(DOMAIN, SUCCESSOR_ISSUE_ID)
    assert issue is not None
    assert issue.dismissed_version is not None


@pytest.mark.parametrize(
    ("disabled_by", "announced"),
    [(None, True), (ConfigEntryDisabler.USER, False)],
    ids=["location_left", "only_taken_over_left"],
)
async def test_successor_notice_goes_with_the_last_active_location(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    setup_integration: Callable,
    disabled_by: ConfigEntryDisabler | None,
    *,
    announced: bool,
) -> None:
    """The successor disables the locations it takes over, then removes them."""
    entry: MockConfigEntry = await setup_integration()
    MockConfigEntry(
        domain=DOMAIN,
        data={"location": "Szeged"},
        unique_id="szeged",
        disabled_by=disabled_by,
    ).add_to_hass(hass)

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    issue = issue_registry.async_get_issue(DOMAIN, SUCCESSOR_ISSUE_ID)
    assert (issue is not None) is announced


async def test_successor_notice_goes_when_the_last_location_is_disabled(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    setup_integration: Callable,
) -> None:
    """Disabling counts only for the last active location."""
    first: MockConfigEntry = await setup_integration()
    second = MockConfigEntry(
        domain=DOMAIN, data={"location": "Szeged"}, unique_id="szeged"
    )
    second.add_to_hass(hass)

    await hass.config_entries.async_set_disabled_by(
        first.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(DOMAIN, SUCCESSOR_ISSUE_ID)

    await hass.config_entries.async_set_disabled_by(first.entry_id, None)
    await hass.config_entries.async_remove(second.entry_id)
    await hass.config_entries.async_set_disabled_by(
        first.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()
    assert not issue_registry.async_get_issue(DOMAIN, SUCCESSOR_ISSUE_ID)


async def test_setup_clears_legacy_parse_repair(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    setup_integration: Callable,
) -> None:
    """Old parser issues do not linger after an upgrade."""
    issue_id = f"parse_error_{ENTRY_ID}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="parse_error",
    )

    await setup_integration()

    assert issue_registry.async_get_issue(DOMAIN, issue_id) is None


async def test_beta_daily_warning_entities_are_removed(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
    setup_integration: Callable,
) -> None:
    """The entities replaced by the phenomenon sensors do not linger."""
    old = [
        entity_registry.async_get_or_create(
            platform, DOMAIN, f"{ENTRY_ID}_{key}", config_entry=config_entry
        ).entity_id
        for platform, key in (
            ("binary_sensor", "daily_warning_today"),
            ("binary_sensor", "daily_warning_tomorrow"),
            ("sensor", "next_daily_warning"),
        )
    ]
    await setup_integration()
    assert [entity_registry.async_get(entity) for entity in old] == [None] * 3
