"""Tests for diagnostics."""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.idokep.api import IdokepApiClientCommunicationError, Page


async def test_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    setup_integration: Callable,
    pages: dict,
) -> None:
    """Diagnostics keep useful weather data without raw text or location clues."""
    pages[Page.HOURLY] += (
        '<div class="genericHourlyAlert"><a class="hover-over" '
        'data-bs-content="Sárga figyelmeztetés: Budapest">'
        '<img class="forecast-alert-icon" src="/Budapest.svg"></a></div>'
    )
    entry = await setup_integration()

    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert result["entry"] == {"entry_id": entry.entry_id}
    assert "location_name" not in result["data"]
    assert result["coordinator"]["last_update_success"] is True
    assert result["coordinator"]["last_exception"] is None
    assert result["coordinator"]["failed_sections"] == []
    assert result["coordinator"]["section_retry_after"] == {}
    assert set(result["coordinator"]["section_fetched_at"]) == {
        "elorejelzes",
        "30napos",
        "current_weather",
        "weather",
    }
    assert result["data"]["temperature"] == 7
    assert result["data"]["hourly_forecast"]["count"] == 36
    assert len(result["data"]["daily_forecast"]["first"]) == 3
    assert result["data"]["alert_counts_by_level"] == {
        "yellow": 1,
        "orange": 0,
        "red": 0,
    }
    assert result["data"]["alert_levels"]["fog"]["today"] == "yellow"
    assert "sunrise" not in result["data"]

    pages[Page.CURRENT] = IdokepApiClientCommunicationError("private detail")
    await entry.runtime_data.coordinator.async_refresh()
    result = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    assert "private detail" not in repr(result)
    assert "Budapest" not in repr(result)
