"""Async HTTP client for idokep.hu (no Home Assistant imports)."""

from __future__ import annotations

import datetime as dt
import math
from contextlib import asynccontextmanager
from email.utils import parsedate_to_datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from urllib.parse import quote

import aiohttp
from yarl import URL

from .parser import BASE_URL, STATION_FIELDS, canonical_location

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Mapping

API_URL = "https://androidapi.idokep.hu/api"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=20, connect=10)
# The API only adds optional data, which must not hold up the website's for long.
API_TIMEOUT = aiohttp.ClientTimeout(total=5)
HTTP_TOO_MANY_REQUESTS = 429

# idokep.hu answers non-browser user agents inconsistently, so mimic a browser.
_HEADERS: Mapping[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "hu-HU,hu;q=0.9,en-US;q=0.8,en;q=0.7",
}


class Page(StrEnum):
    """Időkép resources used by the integration (value is the URL path segment)."""

    CURRENT = "idojaras"
    HOURLY = "elorejelzes"
    DAILY = "30napos"
    ALERTS = "current_weather"
    WIND = "weather"


# Served as JSON by the API of Időkép's Android app instead of the website.
API_PAGES = frozenset({Page.ALERTS, Page.WIND})


class IdokepApiClientError(Exception):
    """Base error for the Időkép client."""


class IdokepApiClientCommunicationError(IdokepApiClientError):
    """Időkép could not be reached or returned an HTTP error."""


class IdokepApiClientRateLimitError(IdokepApiClientCommunicationError):
    """Időkép asked us to slow down (HTTP 429)."""

    def __init__(self, retry_after: float | None) -> None:
        """Initialize with the server provided Retry-After (seconds)."""
        super().__init__(f"Rate limited by idokep.hu (retry after {retry_after}s)")
        self.retry_after = retry_after


def page_url(page: Page, location: str) -> str:
    """Build the URL of a page for a location (percent-encoded canonical name)."""
    name = quote(canonical_location(location), safe="")
    if page in API_PAGES:
        return f"{API_URL}/{page}/{name}/"
    return f"{BASE_URL}/{page}/{name}"


def station_page_url(user: str) -> str:
    """Return the web page of a user's weather station."""
    return f"{BASE_URL}/automata/{quote(user, safe='')}"


def _retry_after(headers: Mapping[str, str]) -> float | None:
    value = headers.get("Retry-After", "")
    try:
        delay = float(value)
    except TypeError, ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
        except TypeError, ValueError, OverflowError:
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=dt.UTC)
        delay = (retry_at - dt.datetime.now(dt.UTC)).total_seconds()
    if not math.isfinite(delay):
        return None
    return max(delay, 0.0)


@asynccontextmanager
async def _get(
    session: aiohttp.ClientSession,
    url: str | URL,
    name: str,
    timeout: aiohttp.ClientTimeout = REQUEST_TIMEOUT,  # noqa: ASYNC109
) -> AsyncGenerator[aiohttp.ClientResponse]:
    """Request a URL and map every failure to an IdokepApiClientError."""
    try:
        async with session.get(url, headers=_HEADERS, timeout=timeout) as response:
            if response.status == HTTP_TOO_MANY_REQUESTS:
                raise IdokepApiClientRateLimitError(_retry_after(response.headers))
            response.raise_for_status()
            yield response
    except TimeoutError as err:
        msg = f"Timeout fetching {url}"
        raise IdokepApiClientCommunicationError(msg) from err
    except UnicodeDecodeError as err:
        msg = f"Invalid text encoding in the {name} response"
        raise IdokepApiClientCommunicationError(msg) from err
    except aiohttp.ClientError as err:
        msg = f"Error fetching {url}: {err}"
        raise IdokepApiClientCommunicationError(msg) from err


async def async_get_bytes(session: aiohttp.ClientSession, url: str) -> bytes:
    """Return a binary file or raise IdokepApiClientCommunicationError."""
    async with _get(session, url, "file") as response:
        return await response.read()


async def async_get_station(session: aiohttp.ClientSession, user: str) -> str:
    """Return the measurements of a user's station in the last day (JSON)."""
    # The API really expects the parameters without a question mark.
    url = (
        f"{API_URL}/station_measurements/"
        f"&user={quote(user, safe='')}&fields={','.join(STATION_FIELDS)}"
    )
    # Already encoded: yarl would turn an escaped "&" of the name into a separator.
    async with _get(session, URL(url, encoded=True), "station") as response:
        return await response.text()


class IdokepApiClient:
    """Fetch raw pages from idokep.hu using a shared aiohttp session."""

    def __init__(self, session: aiohttp.ClientSession, location: str) -> None:
        """Initialize the client for one location."""
        self._session = session
        self.location = location

    async def async_get_page(self, page: Page, location: str | None = None) -> str:
        """
        Return the text of a page or raise IdokepApiClientCommunicationError.

        The API only knows the exact name of a place, so callers can pass the one
        the website resolved the configured location to.
        """
        url = page_url(page, location or self.location)
        timeout = API_TIMEOUT if page in API_PAGES else REQUEST_TIMEOUT
        async with _get(self._session, url, page, timeout) as response:
            return await response.text()
