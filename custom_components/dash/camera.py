"""The camera of an iOS Dash app: a live picture, and on/off for the camera on the device."""

from __future__ import annotations

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import DashError
from .const import LOGGER
from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    # Only devices that report the camera capability get a camera entity (iOS today).
    if "camera" in ((coordinator.data or {}).get("capabilities") or []):
        async_add_entities([DashCamera(coordinator, entry)])


class DashCamera(DashEntity, Camera):
    """The live picture of the device camera. On and off start and stop the camera on the device."""

    _attr_translation_key = "camera"
    _attr_supported_features = CameraEntityFeature.ON_OFF

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry) -> None:
        super().__init__(coordinator, entry, "camera")
        # The base classes do not chain to Camera.__init__, which sets up the stream and WebRTC state.
        Camera.__init__(self)

    @property
    def is_on(self) -> bool:
        return bool(self.status.get("cameraRunning"))

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        """The latest frame. None while the camera is off or the device does not answer."""
        if not self.is_on:
            return None
        try:
            return await self.coordinator.api.get_camera_snapshot()
        except DashError as err:
            LOGGER.debug("Camera snapshot failed: %s", err)
            return None

    async def async_turn_on(self) -> None:
        await self._async_post("/api/camera/start", {"position": "back"})

    async def async_turn_off(self) -> None:
        await self._async_post("/api/camera/stop")
