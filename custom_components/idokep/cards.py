"""Serves the dashboard cards and loads them in the frontend."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import (  # type: ignore[attr-defined]
    StaticPathConfig,
)

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

CARDS_DIR = Path(__file__).parent / "www"
CARDS_MODULE = "idokep-cards.js"


def _content_hash() -> str:
    """Return a hash that changes with any of the card files."""
    digest = hashlib.sha256()
    for path in sorted(CARDS_DIR.glob("*.js")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


async def async_register_cards(hass: HomeAssistant) -> None:
    """Make the cards available on every dashboard."""
    if "frontend" not in hass.config.components:
        return
    # The hash is in the path, not in a query, so that it applies to the modules
    # imported by the main one too. Browsers can then cache all of them.
    version = await hass.async_add_executor_job(_content_hash)
    url = f"/{DOMAIN}_cards/{version}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(url, str(CARDS_DIR), cache_headers=True)]
    )
    add_extra_js_url(hass, f"{url}/{CARDS_MODULE}")
