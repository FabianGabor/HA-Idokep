"""DataUpdateCoordinator for idokep."""

from __future__ import annotations

import asyncio
import datetime as dt
import math
from typing import TYPE_CHECKING, Any

from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    IdokepApiClientCommunicationError,
    IdokepApiClientError,
    IdokepApiClientRateLimitError,
    Page,
)
from .const import (
    CONF_LOCATION,
    DAILY_REFRESH_INTERVAL,
    DOMAIN,
    HOURLY_REFRESH_INTERVAL,
    LOGGER,
    PARSE_FAILURE_ISSUE_THRESHOLD,
    UPDATE_INTERVAL,
)
from .parser import (
    BUDAPEST_TZ,
    IdokepParseError,
    location_matches,
    parse_current,
    parse_daily,
    parse_hourly,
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
}
_REFRESH_INTERVALS: dict[Page, dt.timedelta] = {
    Page.HOURLY: HOURLY_REFRESH_INTERVAL,
    Page.DAILY: DAILY_REFRESH_INTERVAL,
}
_MAX_SECTION_AGE: dict[Page, dt.timedelta] = {
    Page.HOURLY: dt.timedelta(hours=1),
    Page.DAILY: dt.timedelta(hours=26),
}
_MAX_RETRY_AFTER = dt.timedelta(days=7)


def _bounded_retry_after(value: float | None) -> float | None:
    """Return a finite, non-negative retry delay with a safe upper bound."""
    if value is None or not math.isfinite(value):
        return None
    return min(max(value, 0.0), _MAX_RETRY_AFTER.total_seconds())


def parse_issue_id(entry_id: str) -> str:
    """Return the repair issue id for persistent parse failures."""
    return f"parse_error_{entry_id}"


def location_issue_id(entry_id: str) -> str:
    """Return the repair issue id for a location Időkép does not know."""
    return f"location_not_found_{entry_id}"


class IdokepDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """
    Fetch all Időkép pages for one location.

    The current conditions page is required and fetched every cycle. The hourly
    (with alerts) and daily forecast pages are refreshed on slower cadences and
    keep their previous data if a refresh fails.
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
                or now - self.section_fetched_at[page] >= interval
            )
        ]

    def is_section_fresh(self, page: Page, now: dt.datetime | None = None) -> bool:
        """Return whether a cached forecast section is recent enough to use."""
        fetched_at = self.section_fetched_at.get(page)
        max_age = _MAX_SECTION_AGE.get(page)
        if fetched_at is None or max_age is None:
            return False
        return (now or dt_util.utcnow()) - fetched_at <= max_age

    async def _async_fetch_parse(self, page: Page, now: dt.datetime) -> dict[str, Any]:
        html = await self.client.async_get_page(page)
        try:
            return await self.hass.async_add_executor_job(_PARSERS[page], html, now)
        except IdokepParseError:
            raise
        except Exception as err:
            # Unexpected markup makes the parser fail in unforeseen ways.
            msg = f"Unexpected {page} page content: {err!r}"
            raise IdokepParseError(msg) from err

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch and merge all due pages."""
        now = dt_util.utcnow()
        pages = [Page.CURRENT, *self._due_sections(now)]
        results = await asyncio.gather(
            *(self._async_fetch_parse(page, now) for page in pages),
            return_exceptions=True,
        )
        outcome = dict(zip(pages, results, strict=True))

        current = outcome.pop(Page.CURRENT)
        if isinstance(current, BaseException):
            self._raise_current_failure(current)
        self._clear_parse_failures()
        self._check_location(current)

        for page, result in outcome.items():
            self._store_section(page, result, now)

        return self._merge(current, now)

    def _raise_current_failure(self, err: BaseException) -> None:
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
            if self.parse_failures == PARSE_FAILURE_ISSUE_THRESHOLD:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    parse_issue_id(self.config_entry.entry_id),
                    is_fixable=False,
                    severity=ir.IssueSeverity.ERROR,
                    translation_key="parse_error",
                    translation_placeholders=placeholders,
                    learn_more_url="https://github.com/FabianGabor/HA-Idokep/issues",
                )
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="parse_error",
                translation_placeholders=placeholders,
            ) from err
        raise err

    def _clear_parse_failures(self) -> None:
        if self.parse_failures >= PARSE_FAILURE_ISSUE_THRESHOLD:
            ir.async_delete_issue(
                self.hass, DOMAIN, parse_issue_id(self.config_entry.entry_id)
            )
        self.parse_failures = 0

    def _check_location(self, current: dict[str, Any]) -> None:
        issue_id = location_issue_id(self.config_entry.entry_id)
        resolved = current.get("location_name")
        if location_matches(self.location, resolved):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        resolved_name = str(resolved or "unknown")
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="location_not_found",
            translation_placeholders={
                "location": self.location,
                "resolved": resolved_name,
            },
        )
        raise UpdateFailed(
            translation_domain=DOMAIN,
            translation_key="wrong_location",
            translation_placeholders={
                "location": self.location,
                "resolved": resolved_name,
            },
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

    def _merge(self, current: dict[str, Any], now: dt.datetime) -> dict[str, Any]:
        data = dict(current)
        if hourly := self.sections.get(Page.HOURLY):
            cutoff = now - _MAX_SECTION_AGE[Page.HOURLY]
            if not self.is_section_fresh(Page.HOURLY, now):
                hourly = {}
        if hourly:
            data["alerts"] = hourly["alerts"]
            data["alerts_by_level"] = hourly["alerts_by_level"]
            data["hourly_forecast"] = [
                item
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
        return data
