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
from custom_components.idokep.entity import location_unique_id

from .conftest import ENTRY_ID, load_fixture

PECS_PAGE = load_fixture("current_budapest.html").replace(
    "<title>Budapest", "<title>Pécs"
)
DISTRICT_PAGE = load_fixture("current_budapest.html").replace(
    "<title>Budapest", "<title>Budapest XI. ker"
)
FLOW_ERRORS = [
    pytest.param(
        IdokepApiClientCommunicationError("down"),
        {"base": "cannot_connect"},
        id="cannot_connect",
    ),
    pytest.param(RuntimeError("bug"), {"base": "unknown"}, id="unknown"),
    pytest.param(
        "<html>no data</html>", {"base": "cannot_read_data"}, id="parse_error"
    ),
    pytest.param(PECS_PAGE, {"location": "invalid_location"}, id="fallback_location"),
]


@pytest.fixture(autouse=True)
def mock_setup_entry() -> AsyncMock:
    """Do not set up the entry created by the flow."""
    with patch("custom_components.idokep.async_setup_entry", return_value=True) as mock:
        yield mock


@pytest.mark.parametrize(
    ("input_location", "saved_location"),
    [
        (" budapest ", "Budapest"),
        ("pecs", "Pécs"),
        ("Budapest xi kerület", "Budapest XI. ker"),
    ],
)
async def test_user_flow(
    hass: HomeAssistant,
    mock_get_page: AsyncMock,
    pages: dict,
    input_location: str,
    saved_location: str,
) -> None:
    """The entry uses, and the user is shown, the name Időkép resolved."""
    pages[Page.CURRENT] = load_fixture("current_budapest.html").replace(
        "<title>Budapest", f"<title>{saved_location}"
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": input_location}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == saved_location
    assert result["data"] == {"location": saved_location}
    assert result["description_placeholders"] == {"location": saved_location}
    assert result["result"].unique_id == location_unique_id(saved_location)
    mock_get_page.assert_awaited_once_with(Page.CURRENT)


@pytest.mark.parametrize(("response", "errors"), FLOW_ERRORS)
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
    assert result["result"].unique_id == "budapest"


@pytest.mark.parametrize(
    ("configured", "requested", "unique_id"),
    [
        ("Budapest", "budapest", "budapest"),
        ("Budapest XI. ker", "Budapest 11. kerület", "budapest-xi-ker"),
        ("Budapest XI. kerület", "Budapest XI. ker", "budapest"),
    ],
)
async def test_user_flow_already_configured(
    hass: HomeAssistant,
    mock_get_page: AsyncMock,
    configured: str,
    requested: str,
    unique_id: str,
) -> None:
    """The same forecast location cannot be added twice, however a district is spelled."""
    MockConfigEntry(
        domain=DOMAIN, unique_id=unique_id, data={"location": configured}
    ).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": requested}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    mock_get_page.assert_not_awaited()


@pytest.mark.parametrize("configured", ["Budapest", "Budapest XII. ker"])
async def test_user_flow_adds_district_next_to_other_location(
    hass: HomeAssistant,
    mock_get_page: AsyncMock,
    pages: dict,
    configured: str,
) -> None:
    """A district can be added next to Budapest or another district."""
    MockConfigEntry(
        domain=DOMAIN,
        unique_id=location_unique_id(configured),
        data={"location": configured},
    ).add_to_hass(hass)
    pages[Page.CURRENT] = DISTRICT_PAGE
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
        data={"location": "Budapest XI. kerület"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Budapest XI. ker"


async def test_user_flow_rejects_budapest_fallback(
    hass: HomeAssistant, mock_get_page: AsyncMock
) -> None:
    """Budapest served for a district is rejected and named in the error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
        data={"location": "Budapest XI. kerület"},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"location": "invalid_location"}
    assert result["description_placeholders"] == {"resolved": "Budapest"}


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
        result["flow_id"], {"location": "pecs"}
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


@pytest.mark.usefixtures("mock_get_page")
@pytest.mark.parametrize(("response", "errors"), FLOW_ERRORS)
async def test_reconfigure_errors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    pages: dict,
    response: str | Exception,
    errors: dict[str, str],
) -> None:
    """Reconfigure validation errors can recover without replacing the entry."""
    pages[Page.CURRENT] = response
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Szeged"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == errors
    assert config_entry.data == {"location": "Budapest"}

    pages[Page.CURRENT] = PECS_PAGE
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "pecs"}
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
        domain=DOMAIN,
        unique_id="budapest-xi-kerulet",
        data={"location": "Budapest XI. kerület"},
    ).add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, unique_id="szeged", data={"location": "Szeged"}
    )
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"location": "Budapest XI. ker"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
