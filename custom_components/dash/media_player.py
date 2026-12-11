"""The screen of the device as a media player: plays a web address, stops, and turns on and off."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    BrowseMedia,
    MediaClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import COMMANDS, DOMAIN
from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

SUPPORTED_FEATURES = (
    MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.PLAY_MEDIA
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.BROWSE_MEDIA
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.VOLUME_STEP
)

START_ID = "start"

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities([DashMediaPlayer(coordinator, entry)])


class DashMediaPlayer(DashEntity, MediaPlayerEntity):
    """Shows a web address on the screen, like a media player. Playing only accepts web addresses."""

    _attr_translation_key = "player"
    _attr_supported_features = SUPPORTED_FEATURES

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry) -> None:
        super().__init__(coordinator, entry, "media_player")
        self._playing_url: str | None = None

    @property
    def state(self) -> MediaPlayerState | None:
        if not self.status:
            return None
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

    async def async_set_volume_level(self, volume: float) -> None:
        maximum = self.status.get("mediaVolumeMax")
        if not isinstance(maximum, (int, float)) or maximum <= 0:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="no_volume_max")
        await self._volume({"value": str(round(min(max(volume, 0.0), 1.0) * maximum))})

    async def async_mute_volume(self, mute: bool) -> None:
        await self._volume({"mute": "true" if mute else "false"})

    async def async_volume_up(self) -> None:
        await self._volume({"step": "up"})

    async def async_volume_down(self) -> None:
        await self._volume({"step": "down"})

    async def _volume(self, form: dict[str, str]) -> None:
        await self._async_post("/api/volume", form)

    @property
    def media_content_id(self) -> str | None:
        return self._playing_url

    async def async_turn_on(self) -> None:
        await self._command("screen_on")

    async def async_turn_off(self) -> None:
        await self._command("screen_off")

    async def async_play_media(self, media_type: str, media_id: str, **kwargs: Any) -> None:
        """Shows the web address on the screen. The saved start address does not change."""
        if not media_id.startswith(("http://", "https://")):
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="invalid_url")
        await self._async_post("/api/load", {"url": media_id})
        self._playing_url = media_id
        self.async_write_ha_state()

    async def async_media_stop(self) -> None:
        """Goes back to the start address."""
        await self._async_post(COMMANDS["load_start"])
        self._playing_url = None
        self.async_write_ha_state()

    async def _command(self, name: str) -> None:
        await self._async_post(COMMANDS[name])
