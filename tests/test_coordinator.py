"""Tests for the data update coordinator."""

from __future__ import annotations

import datetime as dt
import json
import logging
from collections.abc import Callable
from unittest.mock import AsyncMock, Mock

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.idokep import coordinator as coordinator_module
from custom_components.idokep.api import (
    IdokepApiClientCommunicationError,
    IdokepApiClientRateLimitError,
    Page,
)
from custom_components.idokep.const import (
    DOMAIN,
    HOURLY_REFRESH_INTERVAL,
    SUCCESSOR_ISSUE_ID,
    UPDATE_INTERVAL,
)
from custom_components.idokep.coordinator import (
    IdokepDataUpdateCoordinator,
    location_issue_id,
)

from .conftest import ENTRY_ID, load_fixture


@pytest.fixture
async def coordinator(setup_integration: Callable) -> IdokepDataUpdateCoordinator:
    """Return the coordinator of a loaded entry."""
    entry: MockConfigEntry = await setup_integration()
    return entry.runtime_data.coordinator


def _fetched(mock: AsyncMock) -> list[Page]:
    pages = [call.args[0] for call in mock.await_args_list]
    mock.reset_mock()
    return pages


async def test_section_cadence(
    coordinator: IdokepDataUpdateCoordinator,
    mock_get_page: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Forecast pages are refreshed less often than current conditions."""
    assert coordinator.update_interval == dt.timedelta(minutes=15)
    _fetched(mock_get_page)

    freezer.tick(dt.timedelta(minutes=15))
    await coordinator.async_refresh()
    assert _fetched(mock_get_page) == [Page.CURRENT, Page.ALERTS]

    freezer.tick(dt.timedelta(minutes=15))
    await coordinator.async_refresh()
    assert _fetched(mock_get_page) == [
        Page.CURRENT,
        Page.HOURLY,
        Page.ALERTS,
        Page.WIND,
    ]

    freezer.tick(dt.timedelta(minutes=30))
    await coordinator.async_refresh()
    assert _fetched(mock_get_page) == [
        Page.CURRENT,
        Page.HOURLY,
        Page.DAILY,
        Page.ALERTS,
        Page.WIND,
    ]


async def test_cycles_slightly_shorter_than_the_interval(
    coordinator: IdokepDataUpdateCoordinator,
    mock_get_page: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Home Assistant's timer may fire a moment early; that must not skip a turn."""
    fetched = []
    for _ in range(4):
        _fetched(mock_get_page)
        freezer.tick(UPDATE_INTERVAL - dt.timedelta(seconds=1))
        await coordinator.async_refresh()
        fetched.append(_fetched(mock_get_page))
    assert all(Page.ALERTS in pages for pages in fetched)
    assert [Page.HOURLY in pages for pages in fetched] == [False, True, False, True]
    assert [Page.DAILY in pages for pages in fetched] == [False, False, False, True]


async def test_rate_limited_api_does_not_affect_the_website(
    coordinator: IdokepDataUpdateCoordinator,
    mock_get_page: AsyncMock,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The API is left alone until Retry-After, the website is still read."""
    pages[Page.ALERTS] = IdokepApiClientRateLimitError(3600)
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    _fetched(mock_get_page)
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert Page.ALERTS not in _fetched(mock_get_page)
    assert "alert_levels" in coordinator.data


async def test_alert_levels_of_yesterday_are_dropped(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """In an outage the level of today must not be taken over to the next day."""
    freezer.move_to("2026-12-18T22:50:00+00:00")
    await coordinator.async_refresh()
    pages[Page.ALERTS] = IdokepApiClientCommunicationError("down")
    freezer.move_to("2026-12-18T22:59:00+00:00")
    await coordinator.async_refresh()
    assert "alert_levels" in coordinator.data
    freezer.move_to("2026-12-18T23:05:00+00:00")
    await coordinator.async_refresh()
    assert "alert_levels" not in coordinator.data


async def test_api_is_asked_for_the_resolved_location(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_get_page: AsyncMock,
    setup_integration: Callable,
) -> None:
    """The API only knows the official spelling, unlike the website."""
    hass.config_entries.async_update_entry(config_entry, data={"location": "budapest"})
    await setup_integration()
    assert mock_get_page.await_args_list[0].args == (Page.CURRENT, None)
    assert [call.args for call in mock_get_page.await_args_list[-2:]] == [
        (Page.ALERTS, "Budapest"),
        (Page.WIND, "Budapest"),
    ]


async def test_api_is_not_asked_for_a_wrong_location(
    coordinator: IdokepDataUpdateCoordinator,
    mock_get_page: AsyncMock,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """No data of the place Időkép serves instead is requested."""
    pages[Page.CURRENT] = pages[Page.CURRENT].replace(
        "<title>Budapest", "<title>Szeged"
    )
    _fetched(mock_get_page)
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert _fetched(mock_get_page) == [Page.CURRENT]


async def test_stale_forecast_items_are_dropped(
    coordinator: IdokepDataUpdateCoordinator,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Cached forecasts drop past hours and days between page refreshes."""
    data = coordinator.data
    assert len(data["hourly_forecast"]) == 36
    assert data["daily_forecast"][0]["datetime"] == "2026-12-18"

    # 23:55 Budapest time: the hourly page is not due yet, the day changes soon.
    freezer.move_to("2026-12-18T22:55:00+00:00")
    coordinator.section_fetched_at[Page.HOURLY] = dt.datetime.now(dt.UTC)
    coordinator.section_fetched_at[Page.DAILY] = dt.datetime.now(dt.UTC)
    await coordinator.async_refresh()
    assert coordinator.data["hourly_forecast"][0]["datetime"] == (
        "2026-12-18T23:00:00+01:00"
    )

    freezer.move_to("2026-12-18T23:05:00+00:00")
    await coordinator.async_refresh()
    assert coordinator.data["daily_forecast"][0]["datetime"] == "2026-12-19"


async def test_failed_section_keeps_previous_data(
    coordinator: IdokepDataUpdateCoordinator,
    mock_get_page: AsyncMock,
    pages: dict,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failing forecast page keeps fresh old data, logs once and retries."""
    previous = coordinator.data["hourly_forecast"]
    pages[Page.HOURLY] = IdokepApiClientCommunicationError("boom")

    for _ in range(2):
        freezer.tick(HOURLY_REFRESH_INTERVAL)
        await coordinator.async_refresh()
        assert coordinator.last_update_success
        assert coordinator.data["hourly_forecast"] == previous
    assert caplog.text.count("Could not update the Időkép elorejelzes page") == 1
    assert coordinator.failed_sections == {Page.HOURLY}

    pages[Page.HOURLY] = load_fixture("hourly_budapest.html")
    mock_get_page.reset_mock()
    freezer.tick(UPDATE_INTERVAL)
    with caplog.at_level(logging.INFO):
        await coordinator.async_refresh()
    assert Page.HOURLY in _fetched(mock_get_page)
    assert coordinator.failed_sections == set()
    assert "page for Budapest is back" in caplog.text


async def test_rate_limited_section_waits_for_retry_after(
    coordinator: IdokepDataUpdateCoordinator,
    mock_get_page: AsyncMock,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A rate-limited forecast section is not retried on every coordinator cycle."""
    pages[Page.HOURLY] = IdokepApiClientRateLimitError(3600)
    freezer.tick(HOURLY_REFRESH_INTERVAL)
    await coordinator.async_refresh()
    assert coordinator.section_retry_after[Page.HOURLY] == dt.datetime(
        2026, 12, 18, 18, 0, tzinfo=dt.UTC
    )
    assert Page.HOURLY in _fetched(mock_get_page)

    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert _fetched(mock_get_page) == [Page.CURRENT, Page.ALERTS]

    pages[Page.HOURLY] = load_fixture("hourly_budapest.html")
    freezer.tick(dt.timedelta(minutes=45))
    await coordinator.async_refresh()
    assert Page.HOURLY in _fetched(mock_get_page)
    assert Page.HOURLY not in coordinator.section_retry_after


@pytest.mark.parametrize("retry_after", [None, float("nan")])
async def test_rate_limited_section_without_usable_retry_after(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
    retry_after: float | None,
) -> None:
    """Without a usable Retry-After the section waits for its own interval."""
    pages[Page.HOURLY] = IdokepApiClientRateLimitError(retry_after)
    freezer.tick(HOURLY_REFRESH_INTERVAL)
    await coordinator.async_refresh()
    assert (
        coordinator.section_retry_after[Page.HOURLY]
        == dt.datetime.now(dt.UTC) + HOURLY_REFRESH_INTERVAL
    )


async def test_expired_forecast_sections_are_not_merged(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Forecasts disappear after their maximum age rather than staying stale."""
    pages[Page.HOURLY] = IdokepApiClientCommunicationError("down")
    pages[Page.DAILY] = IdokepApiClientCommunicationError("down")
    freezer.tick(dt.timedelta(hours=27))

    await coordinator.async_refresh()

    assert coordinator.last_update_success
    assert "hourly_forecast" not in coordinator.data
    assert "alerts" not in coordinator.data
    assert "daily_forecast" not in coordinator.data


async def test_unexpected_section_error_propagates(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Programming errors in a section are not swallowed silently."""
    pages[Page.HOURLY] = RuntimeError("bug")
    freezer.tick(HOURLY_REFRESH_INTERVAL)
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert isinstance(coordinator.last_exception, RuntimeError)


async def test_unexpected_current_error_propagates(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Programming errors on the current page are not masked."""
    pages[Page.CURRENT] = RuntimeError("bug")
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert isinstance(coordinator.last_exception, RuntimeError)


async def test_unexpected_parser_exception_is_parse_error(
    coordinator: IdokepDataUpdateCoordinator,
    monkeypatch: pytest.MonkeyPatch,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Parser crashes on odd markup are treated as parse errors."""
    monkeypatch.setitem(
        coordinator_module._PARSERS, Page.CURRENT, Mock(side_effect=TypeError)
    )
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert coordinator.parse_failures == 1


async def test_rate_limit(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """HTTP 429 fails the update and honours Retry-After."""
    pages[Page.CURRENT] = IdokepApiClientRateLimitError(600)
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert coordinator.last_exception.retry_after == 600
    assert coordinator.last_exception.translation_key == "rate_limited"


async def test_unreachable_then_recovers(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Connection errors make the update fail until the site is back."""
    pages[Page.CURRENT] = IdokepApiClientCommunicationError("down")
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert coordinator.last_exception.translation_key == "cannot_connect"

    pages[Page.CURRENT] = load_fixture("current_budapest.html")
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert coordinator.last_update_success


@pytest.mark.parametrize(
    "html",
    ["<html>new layout</html>", '<div class="current-temperature">12 °C</div>'],
    ids=["no_temperature", "no_location"],
)
async def test_parse_failures_log_once_and_recover_without_repair(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
    html: str,
) -> None:
    """Bad upstream markup is logged once, without an unfixable repair."""
    pages[Page.CURRENT] = html
    issue_registry = ir.async_get(coordinator.hass)

    for attempt in range(1, 4):
        freezer.tick(UPDATE_INTERVAL)
        await coordinator.async_refresh()
        assert coordinator.parse_failures == attempt
        assert not coordinator.last_update_success
        assert set(issue_registry.issues) <= {(DOMAIN, SUCCESSOR_ISSUE_ID)}
    assert coordinator.last_exception.translation_key == "parse_error"
    assert caplog.text.count("Error fetching idokep Budapest data") == 1

    pages[Page.CURRENT] = load_fixture("current_budapest.html")
    freezer.tick(UPDATE_INTERVAL)
    with caplog.at_level(logging.INFO):
        await coordinator.async_refresh()
    assert coordinator.parse_failures == 0
    assert coordinator.last_update_success
    assert "Fetching idokep Budapest data recovered" in caplog.text


async def test_location_not_found_issue(
    hass: HomeAssistant,
    issue_registry: ir.IssueRegistry,
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Időkép's Budapest fallback for an unknown place raises a repair issue."""
    issue_key = (DOMAIN, location_issue_id(ENTRY_ID))
    assert issue_registry.async_get_issue(*issue_key) is None

    pages[Page.CURRENT] = load_fixture("current_budapest.html").replace(
        "<title>Budapest", "<title>Szeged"
    )
    previous_temperature = coordinator.data["temperature"]
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    assert coordinator.last_exception.translation_key == "wrong_location"
    assert coordinator.data["temperature"] == previous_temperature
    issue = issue_registry.async_get_issue(*issue_key)
    assert issue is not None
    assert issue.translation_placeholders == {
        "location": "Budapest",
        "resolved": "Szeged",
    }

    pages[Page.CURRENT] = load_fixture("current_budapest.html")
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert issue_registry.async_get_issue(*issue_key) is None


async def test_todays_precipitation_survives_the_evening_page(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A later day's amount is never shown as today's."""
    marker = '<div class="ik dailyForecastCol">'
    before, *columns = pages[Page.CURRENT].split(marker)
    # The first remaining column is the 21st with 8 mm.
    pages[Page.CURRENT] = marker.join([before, *columns[3:]])
    for _ in range(2):
        await coordinator.async_refresh()
        assert coordinator.data["precipitation"] == 0.0

    freezer.tick(dt.timedelta(days=1))
    await coordinator.async_refresh()
    assert "precipitation" not in coordinator.data

    freezer.tick(dt.timedelta(days=2))
    await coordinator.async_refresh()
    assert coordinator.data["precipitation"] == 8.0


async def test_wind_speed_belongs_to_the_hour(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Speeds are matched by time, not by position; missing hours stay empty."""
    first, second, third = coordinator.data["hourly_forecast"][:3]
    assert first["wind_speed"] is not None

    def timestamp(item: dict) -> str:
        return str(int(dt.datetime.fromisoformat(item["datetime"]).timestamp()))

    pages[Page.WIND] = json.dumps(
        {
            "next_hours": [
                {"time": timestamp(third), "wind_speed": "30"},
                {"time": timestamp(first), "wind_speed": "10"},
            ]
        }
    )
    freezer.tick(HOURLY_REFRESH_INTERVAL)
    await coordinator.async_refresh()
    speeds = {
        item["datetime"]: item["wind_speed"]
        for item in coordinator.data["hourly_forecast"]
    }
    assert speeds[first["datetime"]] == 10
    assert speeds[second["datetime"]] is None
    assert speeds[third["datetime"]] == 30


async def test_wind_speed_expires_without_the_forecast(
    coordinator: IdokepDataUpdateCoordinator,
    pages: dict,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An API outage only removes the speed, after an hour."""
    pages[Page.WIND] = IdokepApiClientCommunicationError("down")
    freezer.tick(dt.timedelta(hours=1))
    await coordinator.async_refresh()
    assert coordinator.data["hourly_forecast"][0]["wind_speed"] is not None

    freezer.tick(dt.timedelta(minutes=1))
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    hours = coordinator.data["hourly_forecast"]
    assert hours
    assert all(hour["wind_speed"] is None for hour in hours)
    assert hours[0]["wind_description"]

    pages[Page.WIND] = load_fixture("wind_budapest.json")
    freezer.tick(UPDATE_INTERVAL)
    await coordinator.async_refresh()
    assert coordinator.data["hourly_forecast"][0]["wind_speed"] is not None
