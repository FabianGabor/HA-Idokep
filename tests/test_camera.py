"""Tests for the radar cameras."""

from __future__ import annotations

import asyncio
import datetime as dt
import sys
from collections.abc import Callable, Generator
from http import HTTPStatus
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiohttp import web
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.camera import async_get_image
from homeassistant.components.camera.const import DATA_COMPONENT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.idokep.const import RADAR_IMAGE_URL, RADAR_VIDEO_URL
from custom_components.idokep.radar import (
    RadarError,
    async_extract_frames,
    async_get_radar,
)

from .helpers import entity_id

JPEG = b"\xff\xd8image\xff\xd9"
FRAMES = [b"\xff\xd8one\xff\xd9", b"\xff\xd8two\xff\xd9"]


async def _no_wait(_tasks: object, **_kwargs: object) -> None:
    """Return as if the maximum waiting time had passed."""


def _process(stdout: bytes = b"", returncode: int | None = 0) -> MagicMock:
    process = MagicMock(returncode=returncode)
    process.communicate = AsyncMock(return_value=(stdout, b"note"))
    return process


@pytest.fixture
def ffmpeg() -> Generator[AsyncMock]:
    """Patch the ffmpeg process to return two frames."""
    with patch(
        "custom_components.idokep.radar.asyncio.create_subprocess_exec",
        AsyncMock(return_value=_process(b"".join(FRAMES))),
    ) as mock:
        yield mock


async def test_radar_image_is_fetched_on_demand_and_cached(
    hass: HomeAssistant,
    setup_integration: Callable,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Nothing is downloaded until the camera is viewed, then every 5 minutes."""
    aioclient_mock.get(RADAR_IMAGE_URL, content=JPEG)
    await setup_integration()
    camera = entity_id(hass, "camera", "radar_image")
    video = entity_id(hass, "camera", "radar_video")
    assert aioclient_mock.call_count == 0

    assert (await async_get_image(hass, camera)).content == JPEG
    assert (await async_get_image(hass, video)).content == JPEG
    assert aioclient_mock.call_count == 1

    freezer.tick(dt.timedelta(minutes=5))
    await async_get_image(hass, camera)
    assert aioclient_mock.call_count == 2


async def test_radar_image_outage(
    hass: HomeAssistant,
    setup_integration: Callable,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A recent image survives an outage, an old one is not shown."""
    aioclient_mock.get(RADAR_IMAGE_URL, content=JPEG)
    await setup_integration()
    camera = entity_id(hass, "camera", "radar_image")
    await async_get_image(hass, camera)

    aioclient_mock.clear_requests()
    aioclient_mock.get(RADAR_IMAGE_URL, content=b"<html>")
    freezer.tick(dt.timedelta(minutes=6))
    assert (await async_get_image(hass, camera)).content == JPEG
    await async_get_image(hass, camera)
    assert aioclient_mock.call_count == 1

    freezer.tick(dt.timedelta(minutes=30))
    with pytest.raises(HomeAssistantError):
        await async_get_image(hass, camera)
    assert caplog.text.count("Could not update the Időkép radar image") == 1

    aioclient_mock.clear_requests()
    aioclient_mock.get(RADAR_IMAGE_URL, content=JPEG)
    freezer.tick(dt.timedelta(minutes=1))
    assert (await async_get_image(hass, camera)).content == JPEG


async def test_radar_rate_limit(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Retry-After of the server is respected."""
    aioclient_mock.get(RADAR_IMAGE_URL, status=429, headers={"Retry-After": "600"})
    radar = async_get_radar(hass)
    assert await radar.async_get_image() is None
    freezer.tick(dt.timedelta(minutes=9))
    assert await radar.async_get_image() is None
    assert aioclient_mock.call_count == 1
    freezer.tick(dt.timedelta(minutes=1))
    await radar.async_get_image()
    assert aioclient_mock.call_count == 2


async def test_radar_video_stream(
    hass: HomeAssistant,
    setup_integration: Callable,
    aioclient_mock: AiohttpClientMocker,
    ffmpeg: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The live view loops the frames and decodes the video once."""
    aioclient_mock.get(RADAR_VIDEO_URL, content=b"mp4")
    await setup_integration()
    shown: list[bytes | None] = []

    async def _stream(
        _request: web.Request, image_cb: Callable, *_args: object
    ) -> web.Response:
        for _ in range(3):
            shown.append(await image_cb())
            freezer.tick(0.21)
        aioclient_mock.clear_requests()
        aioclient_mock.get(RADAR_VIDEO_URL, status=500)
        freezer.tick(dt.timedelta(hours=1))
        shown.append(await image_cb())
        return web.Response()

    with patch("custom_components.idokep.camera.async_get_still_stream", _stream):
        entity = hass.data[DATA_COMPONENT].get_entity(
            entity_id(hass, "camera", "radar_video")
        )
        await entity.handle_async_mjpeg_stream(MagicMock())
    assert shown == [FRAMES[0], FRAMES[1], FRAMES[0], None]
    ffmpeg.assert_awaited_once()


async def test_radar_video_stream_unavailable(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    setup_integration: Callable,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """The live view fails cleanly without a video."""
    aioclient_mock.get(RADAR_VIDEO_URL, status=500)
    await setup_integration()
    client = await hass_client()
    response = await client.get(
        f"/api/camera_proxy_stream/{entity_id(hass, 'camera', 'radar_video')}"
    )
    assert response.status == HTTPStatus.BAD_GATEWAY


async def test_slow_download_is_shared(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A slow server is asked once, and the previous image is shown meanwhile."""
    radar = async_get_radar(hass)
    release = asyncio.Event()

    async def _slow(*_args: object) -> bytes:
        await release.wait()
        return FRAMES[0]

    with patch("custom_components.idokep.radar.async_get_bytes", side_effect=_slow) as (
        get_bytes
    ):
        first = asyncio.create_task(radar.async_get_image())
        await asyncio.sleep(0)
        first.cancel()
        second = asyncio.create_task(radar.async_get_image())
        await asyncio.sleep(0)
        release.set()
        assert await second == FRAMES[0]
        get_bytes.assert_called_once()

        release.clear()
        freezer.tick(dt.timedelta(minutes=5))
        with patch("custom_components.idokep.radar.asyncio.wait", _no_wait):
            assert await radar.async_get_image() == FRAMES[0]
        release.set()
        await hass.async_block_till_done(wait_background_tasks=True)


async def test_cancelled_decoding_stops_the_process() -> None:
    """A cancelled decode kills and reaps ffmpeg despite its unread output."""
    create = asyncio.create_subprocess_exec
    script = "import sys\nwhile True: sys.stdout.buffer.write(b'x' * 65536)"
    started: asyncio.Future[asyncio.subprocess.Process] = asyncio.Future()

    async def _flood(*_args: object, **kwargs: int) -> asyncio.subprocess.Process:
        started.set_result(await create(sys.executable, "-c", script, **kwargs))
        return started.result()

    with patch("custom_components.idokep.radar.asyncio.create_subprocess_exec", _flood):
        task = asyncio.create_task(async_extract_frames("ffmpeg", b"mp4"))
        process = await started
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert process.returncode is not None


async def test_extract_frames_errors(ffmpeg: AsyncMock) -> None:
    """A missing, failing or hanging ffmpeg becomes a RadarError."""
    ffmpeg.return_value = _process(b"")
    with pytest.raises(RadarError, match="no readable frames"):
        await async_extract_frames("ffmpeg", b"mp4")

    process = _process(returncode=None)
    process.communicate.side_effect = [TimeoutError, (b"", b"")]
    ffmpeg.return_value = process
    with pytest.raises(RadarError, match="Timeout"):
        await async_extract_frames("ffmpeg", b"mp4")
    process.kill.assert_called_once()

    ffmpeg.side_effect = FileNotFoundError
    with pytest.raises(RadarError, match="Could not start"):
        await async_extract_frames("ffmpeg", b"mp4")
