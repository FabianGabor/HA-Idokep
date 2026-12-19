"""Tests for setup, unload and migrations."""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import AsyncMock

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.idokep.api import IdokepApiClientCommunicationError, Page
from custom_components.idokep.const import DOMAIN
from custom_components.idokep.coordinator import location_issue_id

from .conftest import ENTRY_ID


async def test_setup_and_unload(
    hass: HomeAssistant,
    setup_integration: Callable,
    mock_get_page: AsyncMock,
) -> None:
    """The entry loads with three requests and unloads cleanly."""
    entry: MockConfigEntry = await setup_integration()

    assert entry.state is ConfigEntryState.LOADED
    assert mock_get_page.await_count == 3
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
