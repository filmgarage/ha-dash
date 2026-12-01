"""The screen of the device as a media player: web pages and audio streams, volume, and the screen on and off."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    BrowseMedia,
    MediaClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import DashError
from .const import COMMANDS, DOMAIN
from .coordinator import DashCoordinator
from .entity import DashEntity

SUPPORTED_FEATURES = (
    MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.PLAY_MEDIA
    | MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.BROWSE_MEDIA
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.VOLUME_STEP
)

START_ID = "start"
AUDIO_TYPES = {"music", "audio", "radio", "podcast", "channel"}


def _is_audio(media_type: str) -> bool:
    return media_type in AUDIO_TYPES or media_type.startswith("audio/")


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: DashCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities([DashMediaPlayer(coordinator, entry)])


class DashMediaPlayer(DashEntity, MediaPlayerEntity):
    """Shows a web page or plays an audio stream on the device."""

    _attr_translation_key = "player"
    _attr_supported_features = SUPPORTED_FEATURES

    def __init__(self, coordinator: DashCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "media_player")
        self._playing_url: str | None = None
        self._audio_url: str | None = None

    @property
    def _audio_state(self) -> str | None:
        value = self.status.get("audioState")
        return value if isinstance(value, str) else None

    @property
    def state(self) -> MediaPlayerState | None:
        if not self.status:
            return None
        # Audio keeps playing with the screen off, so it comes first
        if self._audio_state == "playing":
            return MediaPlayerState.PLAYING
        if self._audio_state == "paused":
            return MediaPlayerState.PAUSED
        if self.status.get("screenOn") is False:
            return MediaPlayerState.OFF
        if self._playing_url:
            return MediaPlayerState.PLAYING
        return MediaPlayerState.ON

    async def async_browse_media(
        self,
        media_content_type: str | None = None,
        media_content_id: str | None = None,
    ) -> BrowseMedia:
        """Lists the start address of the screen, which can be played again."""
        start_url = self.status.get("url") or None
        children = []
        if start_url:
            children.append(
                BrowseMedia(
                    media_class=MediaClass.URL,
                    media_content_type="url",
                    media_content_id=start_url,
                    title="Start address",
                    can_play=True,
                    can_expand=False,
                )
            )
        return BrowseMedia(
            media_class=MediaClass.APP,
            media_content_type="app",
            media_content_id=START_ID,
            title=self.name or "DASH",
            can_play=False,
            can_expand=True,
            children=children,
            children_media_class=MediaClass.URL,
        )

    @property
    def volume_level(self) -> float | None:
        """The media volume from 0 to 1, as the app reports it."""
        level = self.status.get("mediaVolume")
        maximum = self.status.get("mediaVolumeMax")
        if not isinstance(level, (int, float)) or not isinstance(maximum, (int, float)) or maximum <= 0:
            return None
        return min(max(level / maximum, 0.0), 1.0)

    @property
    def is_volume_muted(self) -> bool | None:
        value = self.status.get("mediaMuted")
        return value if isinstance(value, bool) else None

    @property
    def media_content_id(self) -> str | None:
        return self._audio_url or self._playing_url

    async def async_turn_on(self) -> None:
        await self._command("screen_on")

    async def async_turn_off(self) -> None:
        await self._command("screen_off")

    async def async_play_media(self, media_type: str, media_id: str, **kwargs: Any) -> None:
        """Plays an audio stream (media type audio or music), or shows a web page (any other type)."""
        if not media_id.startswith(("http://", "https://")):
            raise ServiceValidationError("Only web addresses (http:// or https://) can be played")
        if _is_audio(media_type):
            await self._audio("/api/audio/play", {"url": media_id})
            self._audio_url = media_id
            self._playing_url = None
            await self.coordinator.async_request_refresh()
            return
        try:
            await self.coordinator.api.post("/api/load", {"url": media_id})
        except DashError as err:
            raise HomeAssistantError(f"DASH could not load the address: {err}") from err
        self._playing_url = media_id
        await self.coordinator.async_request_refresh()

    async def async_media_play(self) -> None:
        """Resumes a paused audio stream."""
        await self._audio("/api/audio/resume")
        await self.coordinator.async_request_refresh()

    async def async_media_pause(self) -> None:
        """Pauses the audio stream."""
        await self._audio("/api/audio/pause")
        await self.coordinator.async_request_refresh()

    async def async_media_stop(self) -> None:
        """Stops the audio if it is playing, otherwise goes back to the start address."""
        if self._audio_state in ("playing", "paused"):
            await self._audio("/api/audio/stop")
            self._audio_url = None
            await self.coordinator.async_request_refresh()
            return
        try:
            await self.coordinator.api.post(COMMANDS["load_start"])
        except DashError as err:
            raise HomeAssistantError(f"DASH could not load the start address: {err}") from err
        self._playing_url = None
        await self.coordinator.async_request_refresh()

    async def async_set_volume_level(self, volume: float) -> None:
        maximum = self.status.get("mediaVolumeMax")
        if not isinstance(maximum, (int, float)) or maximum <= 0:
            raise HomeAssistantError("DASH does not report the volume maximum yet")
        await self._volume({"value": str(round(min(max(volume, 0.0), 1.0) * maximum))})

    async def async_mute_volume(self, mute: bool) -> None:
        await self._volume({"mute": "true" if mute else "false"})

    async def async_volume_up(self) -> None:
        await self._volume({"step": "up"})

    async def async_volume_down(self) -> None:
        await self._volume({"step": "down"})

    async def _volume(self, form: dict[str, str]) -> None:
        try:
            await self.coordinator.api.post("/api/volume", form)
        except DashError as err:
            raise HomeAssistantError(f"DASH volume change failed: {err}") from err
        await self.coordinator.async_request_refresh()

    async def _audio(self, path: str, form: dict[str, str] | None = None) -> None:
        try:
            await self.coordinator.api.post(path, form)
        except DashError as err:
            raise HomeAssistantError(f"DASH audio request failed: {err}") from err

    async def _command(self, name: str) -> None:
        try:
            await self.coordinator.api.post(COMMANDS[name])
        except DashError as err:
            raise HomeAssistantError(f"DASH command {name} failed: {err}") from err
        await self.coordinator.async_request_refresh()
