"""DataUpdateCoordinator for idokep."""

from __future__ import annotations

import asyncio
import datetime as dt
import math
from typing import TYPE_CHECKING, Any, NoReturn

from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    API_PAGES,
    IdokepApiClientCommunicationError,
    IdokepApiClientError,
    IdokepApiClientRateLimitError,
    Page,
)
from .const import (
    ALERTS_REFRESH_INTERVAL,
    CONF_LOCATION,
    DAILY_REFRESH_INTERVAL,
    DOMAIN,
    HOURLY_REFRESH_INTERVAL,
    LOGGER,
    UPDATE_INTERVAL,
)
from .parser import (
    BUDAPEST_TZ,
    IdokepParseError,
    location_matches,
    parse_alert_levels,
    parse_current,
    parse_daily,
    parse_hourly,
    parse_wind_speeds,
)

try:  # Added in Home Assistant 2026.12
    from homeassistant.helpers.update_coordinator import (  # type: ignore[attr-defined]
        UpdateFailedUnreachable,
    )
except ImportError:  # pragma: no cover - depends on the installed HA version
    UpdateFailedUnreachable = UpdateFailed

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from .api import IdokepApiClient
    from .data import IdokepConfigEntry

_PARSERS: dict[Page, Callable[[str, dt.datetime | None], dict[str, Any]]] = {
    Page.CURRENT: parse_current,
    Page.HOURLY: parse_hourly,
    Page.DAILY: parse_daily,
    Page.ALERTS: parse_alert_levels,
    Page.WIND: parse_wind_speeds,
}
_REFRESH_INTERVALS: dict[Page, dt.timedelta] = {
    Page.HOURLY: HOURLY_REFRESH_INTERVAL,
    Page.DAILY: DAILY_REFRESH_INTERVAL,
    Page.ALERTS: ALERTS_REFRESH_INTERVAL,
    Page.WIND: HOURLY_REFRESH_INTERVAL,
}
_MAX_SECTION_AGE: dict[Page, dt.timedelta] = {
    Page.HOURLY: dt.timedelta(hours=1),
    Page.DAILY: dt.timedelta(hours=26),
    Page.ALERTS: dt.timedelta(hours=1),
    Page.WIND: dt.timedelta(hours=1),
}
# The time between two cycles can be slightly shorter than the update interval.
_INTERVAL_TOLERANCE = dt.timedelta(minutes=1)
_MAX_RETRY_AFTER = dt.timedelta(days=7)


def _bounded_retry_after(value: float | None) -> float | None:
    """Return a finite, non-negative retry delay with a safe upper bound."""
    if value is None or not math.isfinite(value):
        return None
    return min(max(value, 0.0), _MAX_RETRY_AFTER.total_seconds())


def location_issue_id(entry_id: str) -> str:
    """Return the repair issue id for a location Időkép does not know."""
    return f"location_not_found_{entry_id}"


class IdokepDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """
    Fetch all Időkép pages for one location.

    The current conditions page is required and fetched every cycle. The hourly
    (with alerts) and daily forecast pages and the API's alert levels and wind
    speeds are optional: they have their own cadence and keep their previous data
    if a refresh fails.
    """

    config_entry: IdokepConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: IdokepConfigEntry,
        client: IdokepApiClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN} {config_entry.data[CONF_LOCATION]}",
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self.client = client
        self.sections: dict[Page, dict[str, Any]] = {}
        self.section_fetched_at: dict[Page, dt.datetime] = {}
        self.section_retry_after: dict[Page, dt.datetime] = {}
        self.failed_sections: set[Page] = set()
        self.parse_failures = 0
        self._last_warnings: list[dict[str, Any]] = []
        self._last_warnings_from: str | None = None
        self._last_precipitation: tuple[dt.date, float | None] | None = None

    @property
    def location(self) -> str:
        """Return the configured location."""
        return str(self.config_entry.data[CONF_LOCATION])

    def _due_sections(self, now: dt.datetime) -> list[Page]:
        return [
            page
            for page, interval in _REFRESH_INTERVALS.items()
            if not (
                page in self.section_retry_after
                and now < self.section_retry_after[page]
            )
            and (
                page not in self.sections
                or page in self.failed_sections
                or now - self.section_fetched_at[page] >= interval - _INTERVAL_TOLERANCE
            )
        ]

    def is_section_fresh(self, page: Page, now: dt.datetime | None = None) -> bool:
        """Return whether a cached forecast section is recent enough to use."""
        fetched_at = self.section_fetched_at.get(page)
        max_age = _MAX_SECTION_AGE.get(page)
        if fetched_at is None or max_age is None:
            return False
        return (now or dt_util.utcnow()) - fetched_at <= max_age

    async def _async_fetch_parse(
        self, page: Page, now: dt.datetime, location: str | None = None
    ) -> dict[str, Any]:
        content = await self.client.async_get_page(page, location)
        try:
            return await self.hass.async_add_executor_job(_PARSERS[page], content, now)
        except IdokepParseError:
            raise
        except Exception as err:
            # Unexpected markup makes the parser fail in unforeseen ways.
            msg = f"Unexpected {page} page content: {err!r}"
            raise IdokepParseError(msg) from err

    async def _async_fetch_pages(
        self, pages: list[Page], now: dt.datetime, location: str | None = None
    ) -> dict[Page, dict[str, Any] | BaseException]:
        results = await asyncio.gather(
            *(self._async_fetch_parse(page, now, location) for page in pages),
            return_exceptions=True,
        )
        return dict(zip(pages, results, strict=True))

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch and merge all due pages."""
        now = dt_util.utcnow()
        due = self._due_sections(now)
        outcome = await self._async_fetch_pages(
            [Page.CURRENT, *(page for page in due if page not in API_PAGES)], now
        )

        current = outcome.pop(Page.CURRENT)
        if isinstance(current, BaseException):
            self._raise_current_failure(current)
        self.parse_failures = 0
        location = current["location_name"]
        self._check_location(location)
        # The API rejects names in another spelling, which the website accepts.
        outcome |= await self._async_fetch_pages(
            [page for page in due if page in API_PAGES], now, location
        )

        for page, result in outcome.items():
            self._store_section(page, result, now)

        return self._merge(current, now)

    def _raise_current_failure(self, err: BaseException) -> NoReturn:
        placeholders = {"location": self.location}
        if isinstance(err, IdokepApiClientRateLimitError):
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="rate_limited",
                translation_placeholders=placeholders,
                retry_after=_bounded_retry_after(err.retry_after),
            ) from err
        if isinstance(err, IdokepApiClientCommunicationError):
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={**placeholders, "error": str(err)},
            ) from err
        if isinstance(err, IdokepParseError):
            self.parse_failures += 1
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="parse_error",
                translation_placeholders=placeholders,
            ) from err
        raise err

    def _check_location(self, resolved: str) -> None:
        issue_id = location_issue_id(self.config_entry.entry_id)
        if location_matches(self.location, resolved):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        placeholders = {"location": self.location, "resolved": resolved}
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="location_not_found",
            translation_placeholders=placeholders,
        )
        raise UpdateFailed(
            translation_domain=DOMAIN,
            translation_key="wrong_location",
            translation_placeholders=placeholders,
        )

    def _store_section(
        self, page: Page, result: dict[str, Any] | BaseException, now: dt.datetime
    ) -> None:
        if isinstance(result, dict):
            self.sections[page] = result
            self.section_fetched_at[page] = now
            self.section_retry_after.pop(page, None)
            if page in self.failed_sections:
                self.failed_sections.discard(page)
                LOGGER.info("Időkép %s page for %s is back", page, self.location)
            return
        if not isinstance(result, IdokepApiClientError | IdokepParseError):
            raise result
        if isinstance(result, IdokepApiClientRateLimitError):
            delay = _bounded_retry_after(result.retry_after)
            self.section_retry_after[page] = now + dt.timedelta(
                seconds=(
                    delay
                    if delay is not None
                    else _REFRESH_INTERVALS[page].total_seconds()
                )
            )
        if page not in self.failed_sections:
            self.failed_sections.add(page)
            LOGGER.warning(
                "Could not update the Időkép %s page for %s, keeping previous data: %s",
                page,
                self.location,
                result,
            )

    def _keep_todays_warnings(self, data: dict[str, Any], now: dt.datetime) -> None:
        """Carry today's warnings over once Időkép drops today in the evening."""
        if (first_day := data.get("daily_warnings_from")) is None:
            return
        today = now.astimezone(BUDAPEST_TZ).date().isoformat()
        known_from = self._last_warnings_from
        if first_day > today and known_from is not None and known_from <= today:
            data["daily_warnings"] = [
                *(w for w in self._last_warnings if w["date"] == today),
                *data["daily_warnings"],
            ]
            data["daily_warnings_from"] = today
        self._last_warnings = data["daily_warnings"]
        self._last_warnings_from = data["daily_warnings_from"]

    def _keep_todays_precipitation(
        self, data: dict[str, Any], now: dt.datetime
    ) -> None:
        """Carry today's amount over once Időkép drops today in the evening."""
        today = now.astimezone(BUDAPEST_TZ).date()
        if "precipitation" in data:
            self._last_precipitation = (today, data["precipitation"])
        elif self._last_precipitation and self._last_precipitation[0] == today:
            data["precipitation"] = self._last_precipitation[1]

    def _wind_speed(self, hour: str, now: dt.datetime) -> int | None:
        """Return the wind speed of the API for an hour of the website."""
        if not self.is_section_fresh(Page.WIND, now):
            return None
        speeds: dict[int, int] = self.sections[Page.WIND]["wind_speeds"]
        return speeds.get(int(dt.datetime.fromisoformat(hour).timestamp()))

    def _merge(self, current: dict[str, Any], now: dt.datetime) -> dict[str, Any]:
        data = dict(current)
        self._keep_todays_warnings(data, now)
        self._keep_todays_precipitation(data, now)
        if hourly := self.sections.get(Page.HOURLY):
            cutoff = now - _MAX_SECTION_AGE[Page.HOURLY]
            if not self.is_section_fresh(Page.HOURLY, now):
                hourly = {}
        if hourly:
            data["alerts"] = hourly["alerts"]
            data["alerts_by_level"] = hourly["alerts_by_level"]
            data["hourly_forecast"] = [
                {**item, "wind_speed": self._wind_speed(item["datetime"], now)}
                for item in hourly["hourly_forecast"]
                if dt.datetime.fromisoformat(item["datetime"]) > cutoff
            ]
        if (daily := self.sections.get(Page.DAILY)) and self.is_section_fresh(
            Page.DAILY, now
        ):
            today = now.astimezone(BUDAPEST_TZ).date().isoformat()
            data["daily_forecast"] = [
                item for item in daily["daily_forecast"] if item["datetime"] >= today
            ]
        # After midnight the level of "today" would be yesterday's.
        if (
            (alerts := self.sections.get(Page.ALERTS))
            and self.is_section_fresh(Page.ALERTS, now)
            and self.section_fetched_at[Page.ALERTS].astimezone(BUDAPEST_TZ).date()
            == now.astimezone(BUDAPEST_TZ).date()
        ):
            data["alert_levels"] = alerts["alert_levels"]
        return data
