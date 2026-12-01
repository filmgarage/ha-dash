"""Update entity: shows the app version on the frame and starts an app update from Home Assistant."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import DashError
from .const import DOMAIN
from .coordinator import DashCoordinator
from .entity import DashEntity

_LOGGER = logging.getLogger(__name__)

# States in which the app is busy with an update (reported as updateState in /api/status).
BUSY_STATES = {"checking", "downloading", "installing"}

# The newest release of the Android app. Its tag is the version, its body the release notes.
RELEASE_URL = "https://api.github.com/repos/filmgarage/dash-player-android/releases/latest"
CHECK_INTERVAL = timedelta(hours=6)
REQUEST_TIMEOUT = 15


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: DashCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities([DashAppUpdate(coordinator, entry)])


class DashAppUpdate(DashEntity, UpdateEntity):
    """The DASH app on the frame, with its installed and latest version."""

    _attr_supported_features = UpdateEntityFeature.INSTALL
    _attr_translation_key = "app"
    _attr_should_poll = True

    def __init__(self, coordinator: DashCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "app_update")
        self._release: dict[str, Any] | None = None
        self._checked_at: datetime | None = None

    @property
    def installed_version(self) -> str | None:
        """The version of the app that is running now."""
        return self.status.get("appVersion") or None

    @property
    def latest_version(self) -> str | None:
        """The newest released version from GitHub, or what the app reports. None means unknown."""
        if self._release is not None:
            return self._release["version"]
        return self.status.get("latestVersion") or None

    @property
    def release_summary(self) -> str | None:
        return self._release["notes"] if self._release else None

    @property
    def release_url(self) -> str | None:
        return self._release["url"] if self._release else None

    @property
    def in_progress(self) -> bool:
        """True while the app is checking, downloading or installing an update."""
        return self.status.get("updateState") in BUSY_STATES

    async def async_update(self) -> None:
        """Looks up the newest release on GitHub, at most every six hours."""
        now = dt_util.utcnow()
        if self._checked_at is not None and now - self._checked_at < CHECK_INTERVAL:
            return
        session = async_get_clientsession(self.hass)
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                response = await session.get(RELEASE_URL, headers={"Accept": "application/vnd.github+json"})
                if response.status != 200:
                    _LOGGER.warning("DASH app release lookup returned HTTP %s", response.status)
                    return
                data = await response.json()
        except (TimeoutError, OSError, ValueError) as err:
            _LOGGER.warning("DASH app release lookup failed: %s", err)
            return
        tag = str(data.get("tag_name") or "")
        if not tag:
            return
        self._release = {
            "version": tag.removeprefix("v"),
            "notes": data.get("body") or None,
            "url": data.get("html_url") or None,
        }
        self._checked_at = now

    async def async_install(self, version: str | None, backup: bool, **kwargs) -> None:
        """Starts the update on the frame. The app downloads the release itself and asks the user to confirm."""
        try:
            await self.coordinator.api.post("/api/update/install")
        except DashError as err:
            raise HomeAssistantError(f"DASH update failed to start: {err}") from err
        await self.coordinator.async_request_refresh()
