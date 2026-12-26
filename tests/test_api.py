"""Tests for the idokep.hu HTTP client."""

from __future__ import annotations

import re
from unittest.mock import patch

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.idokep.api import (
    IdokepApiClient,
    IdokepApiClientCommunicationError,
    IdokepApiClientRateLimitError,
    Page,
    async_get_station,
    page_url,
)

URL = "https://www.idokep.hu/idojaras/Budapest"


def test_page_url_quotes_location() -> None:
    """Locations are a single, percent-encoded path segment."""
    assert page_url(Page.DAILY, " Pécs ") == "https://www.idokep.hu/30napos/P%C3%A9cs"
    assert page_url(Page.CURRENT, "a/../b?c") == (
        "https://www.idokep.hu/idojaras/a%2F..%2Fb%3Fc"
    )


def test_page_url_uses_district_name_known_by_idokep() -> None:
    """Other district spellings would silently return Budapest."""
    assert page_url(Page.HOURLY, "Budapest XI. kerület") == (
        "https://www.idokep.hu/elorejelzes/Budapest%20XI.%20ker"
    )


def test_page_url_of_the_api() -> None:
    """The API of the mobile app has another host and a trailing slash."""
    assert page_url(Page.ALERTS, "Győr") == (
        "https://androidapi.idokep.hu/api/current_weather/Gy%C5%91r/"
    )


async def test_get_page_of_another_spelling(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The given name replaces the configured one."""
    aioclient_mock.get(page_url(Page.ALERTS, "Budapest"), text="{}")
    client = IdokepApiClient(async_get_clientsession(hass), "budapest")

    assert await client.async_get_page(Page.ALERTS, "Budapest") == "{}"


@pytest.mark.parametrize(("page", "seconds"), [(Page.ALERTS, 5), (Page.CURRENT, 20)])
async def test_api_has_a_short_timeout(
    hass: HomeAssistant, page: Page, seconds: int
) -> None:
    """A hanging API must not hold up the data of the website for long."""
    session = async_get_clientsession(hass)
    with (
        patch.object(session, "get", side_effect=TimeoutError) as get,
        pytest.raises(IdokepApiClientCommunicationError),
    ):
        await IdokepApiClient(session, "Budapest").async_get_page(page)
    assert get.call_args.kwargs["timeout"].total == seconds


async def test_get_station(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The user name can't add parameters or leave the path."""
    aioclient_mock.get(re.compile("^https://androidapi.idokep.hu/"), text="{}")
    session = async_get_clientsession(hass)

    assert await async_get_station(session, "a/b&c=é") == "{}"
    url = aioclient_mock.mock_calls[0][1]
    assert url.raw_path == (
        "/api/station_measurements/&user=a%2Fb%26c%3D%C3%A9"
        "&fields=hom,p,szelirany,szelero,szellokes,rh,csap1,csap24"
    )


async def test_get_page(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """The page HTML is returned."""
    aioclient_mock.get(URL, text="<html>ok</html>")
    client = IdokepApiClient(async_get_clientsession(hass), "Budapest")

    assert await client.async_get_page(Page.CURRENT) == "<html>ok</html>"
    assert aioclient_mock.call_count == 1


@pytest.mark.parametrize(
    ("headers", "retry_after"),
    [
        ({"Retry-After": "120"}, 120.0),
        ({"Retry-After": "Fri, 18 Dec 2026 17:00:00 GMT"}, 1800.0),
        ({"Retry-After": "Fri, 18 Dec 2026 16:00:00 GMT"}, 0.0),
        ({"Retry-After": "Fri, 18 Dec 2026 17:00:00 -0000"}, 1800.0),
        ({"Retry-After": "soon"}, None),
        ({"Retry-After": "nan"}, None),
        ({"Retry-After": "inf"}, None),
        ({}, None),
    ],
)
async def test_rate_limited(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    headers: dict[str, str],
    retry_after: float | None,
) -> None:
    """HTTP 429 raises a dedicated error carrying Retry-After."""
    aioclient_mock.get(URL, status=429, headers=headers)
    client = IdokepApiClient(async_get_clientsession(hass), "Budapest")

    with pytest.raises(IdokepApiClientRateLimitError) as exc_info:
        await client.async_get_page(Page.CURRENT)
    assert exc_info.value.retry_after == retry_after


@pytest.mark.parametrize(
    "kwargs",
    [
        {"status": 500},
        {"exc": TimeoutError()},
        {"exc": aiohttp.ClientError()},
        {"content": b"\xff", "headers": {"Content-Type": "text/html; charset=utf-8"}},
    ],
)
async def test_communication_errors(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, kwargs: dict
) -> None:
    """Server errors, timeouts and undecodable responses become communication errors."""
    aioclient_mock.get(URL, **kwargs)
    client = IdokepApiClient(async_get_clientsession(hass), "Budapest")

    with pytest.raises(IdokepApiClientCommunicationError):
        await client.async_get_page(Page.CURRENT)
