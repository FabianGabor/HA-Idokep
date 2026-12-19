"""Tests for the config flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.idokep.api import IdokepApiClientCommunicationError, Page
from custom_components.idokep.const import DOMAIN

from .conftest import ENTRY_ID, load_fixture

PECS_PAGE = load_fixture("current_budapest.html").replace(
    "<title>Budapest", "<title>Pécs"
)


@pytest.fixture(autouse=True)
def mock_setup_entry() -> AsyncMock:
    """Do not set up the entry created by the flow."""
    with patch("custom_components.idokep.async_setup_entry", return_value=True) as mock:
        yield mock


async def test_user_flow(
    hass: HomeAssistant, mock_get_page: AsyncMock, mock_setup_entry: AsyncMock
) -> None:
    """A known location creates an entry with a stripped name."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": " Budapest "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Budapest"
    assert result["data"] == {"location": "Budapest"}
    assert result["result"].unique_id == "budapest"
    mock_get_page.assert_awaited_once_with(Page.CURRENT)


@pytest.mark.parametrize(
    ("response", "errors"),
    [
        (IdokepApiClientCommunicationError("down"), {"base": "cannot_connect"}),
        (RuntimeError("bug"), {"base": "unknown"}),
        ("<html>no data</html>", {"location": "invalid_location"}),
        (PECS_PAGE, {"location": "invalid_location"}),
    ],
    ids=["cannot_connect", "unknown", "parse_error", "fallback_location"],
)
async def test_user_flow_errors_then_recovers(
    hass: HomeAssistant,
    mock_get_page: AsyncMock,
    pages: dict,
    response: str | Exception,
    errors: dict[str, str],
) -> None:
    """Validation errors are shown and the flow can recover."""
    pages[Page.CURRENT] = response
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Budapest"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors

    pages[Page.CURRENT] = load_fixture("current_budapest.html")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Budapest"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_user_flow_already_configured(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_get_page: AsyncMock
) -> None:
    """The same location cannot be added twice (no request is made)."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "budapest"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    mock_get_page.assert_not_awaited()


async def test_reconfigure(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    pages: dict,
    mock_get_page: AsyncMock,
) -> None:
    """The location can be changed; the entry id stays the same."""
    pages[Page.CURRENT] = PECS_PAGE
    result = await config_entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Pécs"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data == {"location": "Pécs"}
    assert config_entry.title == "Pécs"
    assert config_entry.unique_id == "pecs"


async def test_reconfigure_same_location(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_get_page: AsyncMock
) -> None:
    """Re-submitting the configured location does not abort as a duplicate."""
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Budapest"}
    )
    assert result["reason"] == "reconfigure_successful"


async def test_reconfigure_errors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    pages: dict,
    mock_get_page: AsyncMock,
) -> None:
    """Reconfigure validation errors can recover without replacing the entry."""
    pages[Page.CURRENT] = IdokepApiClientCommunicationError("down")
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Szeged"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}

    pages[Page.CURRENT] = PECS_PAGE
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Pécs"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.entry_id == ENTRY_ID
    assert config_entry.unique_id == "pecs"
    assert config_entry.data == {"location": "Pécs"}


async def test_reconfigure_to_existing_location(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_get_page: AsyncMock,
) -> None:
    """Reconfiguring onto another configured location aborts."""
    MockConfigEntry(
        domain=DOMAIN, unique_id="szeged", data={"location": "Szeged"}
    ).add_to_hass(hass)
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Szeged"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
