"""Tests for the dashboard cards served by the integration."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, UrlManager
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.idokep import cards
from custom_components.idokep.const import DOMAIN


@pytest.fixture
def frontend(hass: HomeAssistant) -> UrlManager:
    """Pretend that the frontend is set up; its package is not installed here."""
    manager = UrlManager(lambda _change, _url: None, [])
    hass.data[DATA_EXTRA_MODULE_URL] = manager
    hass.config.components.add("frontend")
    return manager


async def test_cards_are_served_and_loaded(
    hass: HomeAssistant,
    frontend: UrlManager,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    """The frontend gets one module, and its imports are served next to it."""
    assert await async_setup_component(hass, DOMAIN, {})
    (url,) = frontend.urls
    assert url.startswith("/idokep_cards/")
    client = await hass_client_no_auth()
    for name in (cards.CARDS_MODULE, "card.js"):
        response = await client.get(f"{url.rpartition('/')[0]}/{name}")
        assert response.status == 200
        assert "javascript" in response.headers["Content-Type"]
        assert "max-age" in response.headers["Cache-Control"]


async def test_cards_are_registered_once_for_several_locations(
    hass: HomeAssistant,
    frontend: UrlManager,
    config_entry: MockConfigEntry,
    setup_integration: Callable[[], object],
) -> None:
    """Setting up or reloading an entry adds nothing."""
    await setup_integration()
    urls = frontend.urls
    assert len(urls) == 1
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert frontend.urls == urls


async def test_integration_works_without_the_frontend(
    hass: HomeAssistant, setup_integration: Callable[[], object]
) -> None:
    """A Home Assistant without the frontend has no cards but has the entities."""
    await setup_integration()
    assert DATA_EXTRA_MODULE_URL not in hass.data
    assert hass.states.async_entity_ids("weather")


def test_url_changes_with_the_files(tmp_path: Path) -> None:
    """Browsers cache the files, so every change needs a new address."""
    (tmp_path / "a.js").write_text("1")
    with patch.object(cards, "CARDS_DIR", tmp_path):
        first = cards._content_hash()
        assert cards._content_hash() == first
        (tmp_path / "a.js").write_text("2")
        second = cards._content_hash()
        (tmp_path / "a.js").rename(tmp_path / "b.js")
        assert len({first, second, cards._content_hash()}) == 3
