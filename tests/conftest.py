"""Shared fixtures for the Időkép tests."""

from __future__ import annotations

from collections.abc import AsyncGenerator, Callable, Generator
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.idokep.api import Page
from custom_components.idokep.const import DOMAIN
from custom_components.idokep.observations import async_get_observation_coordinator

FIXTURES = Path(__file__).parent / "fixtures"
# Time the HTML fixtures were captured (Europe/Budapest is UTC+1 in December).
FROZEN_TIME = "2026-12-18T16:30:00+00:00"
ENTRY_ID = "01TESTENTRYID"

PAGE_FIXTURES: dict[Page, str] = {
    Page.CURRENT: "current_budapest.html",
    Page.HOURLY: "hourly_budapest.html",
    Page.DAILY: "daily_budapest.html",
    Page.ALERTS: "alerts_budapest.json",
    Page.WIND: "wind_budapest.json",
}


def load_fixture(name: str) -> str:
    """Return the content of a fixture file."""
    return (FIXTURES / name).read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(
    enable_custom_integrations: None,
) -> None:
    """Enable loading the custom integration in every test."""


@pytest.fixture(autouse=True)
def frozen_time(freezer) -> None:  # noqa: ANN001
    """Run every test at the time the fixtures were captured."""
    freezer.move_to(FROZEN_TIME)


@pytest.fixture(autouse=True)
def mock_ffmpeg_version() -> Generator[None]:
    """Set up the ffmpeg integration without the ffmpeg binary."""
    with patch(
        "homeassistant.components.ffmpeg.FFVersion.get_version", return_value="7.1"
    ):
        yield


@pytest.fixture(autouse=True)
def observations() -> Generator[AsyncMock]:
    """Serve the Időkép map data (an exception can be set per test)."""
    with patch(
        "custom_components.idokep.observations.async_get_bytes",
        AsyncMock(return_value=load_fixture("observations.json").encode()),
    ) as mock:
        yield mock


@pytest.fixture
def pages() -> dict[Page, str | Exception]:
    """Return the responses served per page (mutable per test)."""
    return {page: load_fixture(name) for page, name in PAGE_FIXTURES.items()}


@pytest.fixture
def mock_get_page(
    pages: dict[Page, str | Exception],
) -> Generator[AsyncMock]:
    """Patch the HTTP client to serve fixture pages."""

    async def _get_page(page: Page, _location: str | None = None) -> str:
        result = pages[page]
        if isinstance(result, Exception):
            raise result
        return result

    with patch(
        "custom_components.idokep.api.IdokepApiClient.async_get_page",
        AsyncMock(side_effect=_get_page),
    ) as mock:
        yield mock


@pytest.fixture
def config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Return a Budapest config entry added to hass."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Budapest",
        unique_id="budapest",
        entry_id=ENTRY_ID,
        data={"location": "Budapest"},
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def setup_integration(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_get_page: AsyncMock,
) -> AsyncGenerator[Callable[[], object]]:
    """Return a coroutine factory that sets up the config entry."""

    async def _setup() -> MockConfigEntry:
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
        return config_entry

    yield _setup
    # A download that outlives its entry leaves the cooldown timer running.
    await async_get_observation_coordinator(hass).async_shutdown()
