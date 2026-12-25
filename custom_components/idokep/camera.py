"""Camera platform for idokep: the radar image and the radar video."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from homeassistant.components.camera import (
    Camera,
    CameraEntityDescription,
    async_get_still_stream,
)

from .const import RADAR_FRAMES_PER_SECOND
from .entity import IdokepEntity
from .radar import IdokepRadar, async_get_radar

if TYPE_CHECKING:
    from aiohttp import web
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .coordinator import IdokepDataUpdateCoordinator
    from .data import IdokepConfigEntry

PARALLEL_UPDATES = 0

IMAGE_DESCRIPTION = CameraEntityDescription(
    key="radar_image", translation_key="radar_image"
)
VIDEO_DESCRIPTION = CameraEntityDescription(
    key="radar_video", translation_key="radar_video"
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: IdokepConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the radar cameras."""
    coordinator = entry.runtime_data.coordinator
    radar = async_get_radar(hass)
    async_add_entities(
        [
            IdokepRadarCamera(coordinator, IMAGE_DESCRIPTION, radar),
            IdokepRadarVideoCamera(coordinator, VIDEO_DESCRIPTION, radar),
        ]
    )


class IdokepRadarCamera(IdokepEntity, Camera):
    """The latest radar image, downloaded only while somebody looks at it."""

    def __init__(
        self,
        coordinator: IdokepDataUpdateCoordinator,
        entity_description: CameraEntityDescription,
        radar: IdokepRadar,
    ) -> None:
        """Initialize the camera."""
        super().__init__(coordinator)
        Camera.__init__(self)
        self.entity_description = entity_description
        self._radar = radar
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{entity_description.key}"
        )

    @property
    def available(self) -> bool:
        """The radar does not depend on the pages of the location."""
        return True

    async def async_camera_image(
        self,
        width: int | None = None,  # noqa: ARG002
        height: int | None = None,  # noqa: ARG002
    ) -> bytes | None:
        """Return the latest radar image."""
        return await self._radar.async_get_image()


class IdokepRadarVideoCamera(IdokepRadarCamera):
    """
    The radar video played in a loop as an MJPEG stream.

    Still pictures show the radar image, so the video is only downloaded and
    decoded when the live view is open.
    """

    async def handle_async_mjpeg_stream(
        self, request: web.Request
    ) -> web.StreamResponse | None:
        """Stream the frames of the radar video."""
        if not await self._radar.async_get_frames():
            return None
        started = time.monotonic()

        async def current_frame() -> bytes | None:
            # Keep playing the previous video while a newer one is downloaded.
            if not (frames := await self._radar.async_get_frames(max_wait=0)):
                return None
            elapsed = time.monotonic() - started
            return frames[int(elapsed * RADAR_FRAMES_PER_SECOND) % len(frames)]

        return await async_get_still_stream(
            request, current_frame, self.content_type, 1 / RADAR_FRAMES_PER_SECOND
        )
