"""On-demand access to the nationwide Időkép radar image and video."""

from __future__ import annotations

import asyncio
import datetime as dt
from io import BytesIO
from typing import TYPE_CHECKING

from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.singleton import singleton
from homeassistant.util import dt as dt_util
from PIL import Image

from .api import IdokepApiClientError, IdokepApiClientRateLimitError, async_get_bytes
from .const import (
    LOGGER,
    RADAR_FRAMES_PER_SECOND,
    RADAR_IMAGE_URL,
    RADAR_MAX_AGE,
    RADAR_REFRESH_INTERVAL,
    RADAR_SIZE,
    RADAR_SQUEEZED_SIZE,
    RADAR_VIDEO_URL,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from homeassistant.core import HomeAssistant

_RETRY_INTERVAL = dt.timedelta(minutes=1)
_MAX_RETRY_AFTER = dt.timedelta(days=1)
_FFMPEG_TIMEOUT = 60
# Home Assistant gives up on a camera image after 10 seconds.
_MAX_WAIT = 5.0
_JPEG_END = b"\xff\xd9"
_JPEG_QUALITY = 90


class RadarError(Exception):
    """The downloaded radar content is not usable."""


def restore_proportions(data: bytes) -> bytes:
    """
    Stretch the squeezed radar image to the proportions of the video.

    An image of any other size is returned as it is, because Időkép may start to
    publish an undistorted one.
    """
    try:
        with Image.open(BytesIO(data), formats=["JPEG"]) as image:
            image.load()
            if image.size != RADAR_SQUEEZED_SIZE:
                return data
            output = BytesIO()
            image.resize(RADAR_SIZE, Image.Resampling.LANCZOS).save(
                output, "JPEG", quality=_JPEG_QUALITY
            )
    except (OSError, Image.DecompressionBombError) as err:
        msg = f"The radar image is not a readable JPEG file: {err}"
        raise RadarError(msg) from err
    return output.getvalue()


def split_jpegs(data: bytes) -> list[bytes]:
    """Split concatenated JPEG images as written by ffmpeg's image2pipe."""
    frames: list[bytes] = []
    start = 0
    # The end marker cannot occur inside the compressed data of a frame.
    while (end := data.find(_JPEG_END, start)) != -1:
        end += len(_JPEG_END)
        frames.append(data[start:end])
        start = end
    return frames


async def async_extract_frames(binary: str, video: bytes) -> list[bytes]:
    """Decode an MP4 video to JPEG frames."""
    args = ("-v", "error", "-i", "pipe:0", "-an", "-r", str(RADAR_FRAMES_PER_SECOND))
    output = ("-c:v", "mjpeg", "-q:v", "5", "-f", "image2pipe", "pipe:1")
    try:
        process = await asyncio.create_subprocess_exec(
            binary,
            *args,
            *output,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as err:
        msg = f"Could not start ffmpeg: {err}"
        raise RadarError(msg) from err
    try:
        async with asyncio.timeout(_FFMPEG_TIMEOUT):
            stdout, stderr = await process.communicate(video)
    except TimeoutError as err:
        msg = "Timeout decoding the radar video"
        raise RadarError(msg) from err
    finally:
        if process.returncode is None:
            process.kill()
            # wait() alone can hang forever while unread output fills the pipe.
            await process.communicate()
    if stderr:
        LOGGER.debug("ffmpeg: %s", stderr.decode(errors="replace").strip())
    if not (frames := split_jpegs(stdout)):
        msg = "The radar video has no readable frames"
        raise RadarError(msg)
    return frames


class _CachedResource[T]:
    """
    Fetch a resource only when it is requested and the cached one is old.

    The download runs in its own task, so viewers share it and a viewer who
    leaves (or Home Assistant's camera timeout) does not cancel it.
    """

    def __init__(
        self, hass: HomeAssistant, name: str, fetch: Callable[[], Awaitable[T]]
    ) -> None:
        self._hass = hass
        self._name = name
        self._fetch = fetch
        self._task: asyncio.Task[None] | None = None
        self._value: T | None = None
        self._fetched_at: dt.datetime | None = None
        self._next_fetch: dt.datetime | None = None
        self._failed = False

    async def async_get(self, *, max_wait: float = _MAX_WAIT) -> T | None:
        """
        Return the resource, or None when no recent one is available.

        With a recent copy at hand, wait at most max_wait seconds for a newer one.
        """
        now = dt_util.utcnow()
        if (self._task is None or self._task.done()) and (
            self._next_fetch is None or now >= self._next_fetch
        ):
            self._task = self._hass.async_create_background_task(
                self._async_refresh(), f"idokep {self._name}"
            )
        if self._task is not None and not self._task.done():
            await asyncio.wait(
                {self._task}, timeout=max_wait if self._recent() is not None else None
            )
        return self._recent()

    def _recent(self) -> T | None:
        if (
            self._fetched_at is None
            or dt_util.utcnow() - self._fetched_at > RADAR_MAX_AGE
        ):
            self._value = None
        return self._value

    async def _async_refresh(self) -> None:
        delay = _RETRY_INTERVAL
        try:
            self._value = await self._fetch()
        except (IdokepApiClientError, RadarError) as err:
            if isinstance(err, IdokepApiClientRateLimitError):
                seconds = err.retry_after or RADAR_REFRESH_INTERVAL.total_seconds()
                delay = dt.timedelta(
                    seconds=min(seconds, _MAX_RETRY_AFTER.total_seconds())
                )
            if not self._failed:
                self._failed = True
                LOGGER.warning("Could not update the Időkép %s: %s", self._name, err)
        else:
            self._fetched_at = dt_util.utcnow()
            delay = RADAR_REFRESH_INTERVAL
            if self._failed:
                self._failed = False
                LOGGER.info("The Időkép %s is back", self._name)
        finally:
            # Also after an unexpected error, so that it is not retried in a loop.
            self._next_fetch = dt_util.utcnow() + delay


class IdokepRadar:
    """The radar covers the whole country, so all locations share one instance."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize without downloading anything."""
        self._hass = hass
        self._image = _CachedResource(hass, "radar image", self._async_fetch_image)
        self._frames = _CachedResource(hass, "radar video", self._async_fetch_frames)

    async def async_get_image(self) -> bytes | None:
        """Return the latest radar image (JPEG)."""
        return await self._image.async_get()

    async def async_get_frames(
        self, *, max_wait: float = _MAX_WAIT
    ) -> list[bytes] | None:
        """Return the frames (JPEG) of the latest radar video."""
        return await self._frames.async_get(max_wait=max_wait)

    async def _async_fetch_image(self) -> bytes:
        image = await async_get_bytes(
            async_get_clientsession(self._hass), RADAR_IMAGE_URL
        )
        return await self._hass.async_add_executor_job(restore_proportions, image)

    async def _async_fetch_frames(self) -> list[bytes]:
        video = await async_get_bytes(
            async_get_clientsession(self._hass), RADAR_VIDEO_URL
        )
        return await async_extract_frames(get_ffmpeg_manager(self._hass).binary, video)


@callback
@singleton("idokep_radar")
def async_get_radar(hass: HomeAssistant) -> IdokepRadar:
    """Return the radar shared by all config entries."""
    return IdokepRadar(hass)
