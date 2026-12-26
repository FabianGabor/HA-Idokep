"""Tests for the dashboard cards served by the integration."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from types import MappingProxyType
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, UrlManager
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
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
    """Another location or a reload registers nothing again."""
    MockConfigEntry(
        domain=DOMAIN, unique_id="budapest-2", data={"location": "Budapest"}
    ).add_to_hass(hass)
    with patch.object(cards, "add_extra_js_url") as add_url:
        await setup_integration()
        assert await hass.config_entries.async_reload(config_entry.entry_id)
        await hass.async_block_till_done()
    assert len(hass.config_entries.async_loaded_entries(DOMAIN)) == 2
    add_url.assert_called_once()


async def test_integration_works_without_the_frontend(
    hass: HomeAssistant, setup_integration: Callable[[], object]
) -> None:
    """A Home Assistant without the frontend has no cards but has the entities."""
    await setup_integration()
    assert DATA_EXTRA_MODULE_URL not in hass.data
    assert hass.states.async_entity_ids("weather")


def _object_keys(source: str, name: str) -> dict[str, str]:
    """Return the entries of a constant object in a card module."""
    match = re.search(rf"const {name} = {{(.*?)}};", source, re.DOTALL)
    assert match is not None, name
    return dict(re.findall(r'(\w+): "([^"]+)"', match[1]))


async def test_cards_use_existing_entities(
    hass: HomeAssistant, config_entry: MockConfigEntry, setup_integration: Callable
) -> None:
    """The cards find entities by translation key, so a renamed one would go blank."""
    for number in (1, 2):
        hass.config_entries.async_add_subentry(
            config_entry,
            ConfigSubentry(
                data=MappingProxyType({"user": f"user{number}"}),
                subentry_type="station",
                title=f"Hely {number} (user{number})",
                unique_id=str(number),
            ),
        )
    timestamp = int(dt_util.utcnow().timestamp()) - 60
    values = {"hom": 1, "p": 1000, "rh": 80, "szelirany": 90, "szelero": 1}
    values |= {"szellokes": 2, "csap1": 0, "csap24": 0}
    record = {"timestamp": timestamp, **values}
    stations = [
        json.dumps({"id": str(number), "helyseg": "Hely", "data": [record]})
        for number in (1, 2)
    ]
    with patch(
        "custom_components.idokep.stations.async_get_station",
        AsyncMock(side_effect=stations),
    ):
        await setup_integration()
        await hass.async_block_till_done(wait_background_tasks=True)

    existing = {
        f"{entry.domain}.{entry.translation_key}"
        for entry in er.async_get(hass).entities.values()
        if entry.platform == DOMAIN
    }
    modules = {path.name: path.read_text() for path in cards.CARDS_DIR.glob("*.js")}
    source = "\n".join(modules.values())
    used = {
        *(f"sensor.{key}" for key in re.findall(r'\.sensor\("(\w+)"\)', source)),
        *re.findall(r'entities\["(sensor\.\w+)"\]', source),
        *(
            f"binary_sensor.{key}"
            for key in re.findall(r'\.binarySensor\("(\w+)"\)', source)
        ),
        *(f"sensor.{key}" for key in re.findall(r'phenomenon\("(\w+)"\)', source)),
        *(f"binary_sensor.alert_{level}" for level in ("yellow", "orange", "red")),
        *(
            f"sensor.alert_{k}"
            for k in _object_keys(modules["alerts.js"], "TYPE_ICONS")
        ),
    }
    station_keys = _object_keys(modules["stations.js"], "STATION_KEYS")
    used |= {f"sensor.{key}" for key in station_keys.values()}
    used |= {f"sensor.measured_{key}" for key in station_keys}
    assert len(used) > 30
    assert used - existing == set()

    (model,) = re.findall(r'model: "([^"]+)"', modules["stations.js"])
    devices = dr.async_entries_for_config_entry(
        dr.async_get(hass), config_entry.entry_id
    )
    assert sum(device.model == model for device in devices) == 2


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
