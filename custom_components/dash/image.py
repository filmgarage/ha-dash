"""The screen of the device as an image, taken through the control API while it is in use."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .api import DashApi, DashError
from .const import LOGGER
from .coordinator import DashConfigEntry
from .device import device_info

# A new screenshot is taken at most this often.
SCREENSHOT_MAX_AGE = timedelta(minutes=5)
# The entity counts as in use while someone requested the image within this window.
# Only then does the background refresh take new screenshots; an unused entity costs the device nothing.
IN_USE_WINDOW = timedelta(minutes=15)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    runtime = entry.runtime_data
    # The iOS app has no screenshot endpoint, so there is no image entity for it.
    if (runtime.coordinator.data or {}).get("platform") == "ios":
        return
    async_add_entities([DashScreenshot(hass, entry, runtime.api, runtime.coordinator.data)])


class DashScreenshot(ImageEntity):
    """A PNG of the current screen. Refreshed every SCREENSHOT_MAX_AGE while it is in use."""

    _attr_has_entity_name = True
    _attr_translation_key = "screenshot"
    _attr_content_type = "image/png"

    def __init__(
        self, hass: HomeAssistant, entry: DashConfigEntry, api: DashApi, api_status: dict | None = None
    ) -> None:
        super().__init__(hass)
        self._api = api
        self._attr_unique_id = f"{entry.entry_id}_screenshot"
        self._attr_device_info = device_info(entry, api_status)
        self._image: bytes | None = None
        self._last_requested: datetime | None = None
        self._lock = asyncio.Lock()

    async def async_added_to_hass(self) -> None:
        """Starts the refresh that only does work while the image is in use."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_time_interval(self.hass, self._async_refresh, SCREENSHOT_MAX_AGE)
        )

    async def _async_refresh(self, _now: datetime) -> None:
        """Takes a new screenshot and writes the state, so open dashboards ask for the new picture."""
        last = self._last_requested
        if last is None or dt_util.utcnow() - last > IN_USE_WINDOW:
            return
        async with self._lock:
            await self._async_capture(force=True)
        self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        """Returns the picture, and takes a new one only when the last is older than SCREENSHOT_MAX_AGE."""
        self._last_requested = dt_util.utcnow()
        async with self._lock:
            return await self._async_capture(force=False)

    async def _async_capture(self, force: bool) -> bytes | None:
        """Asks the device for a screenshot. A failed attempt keeps the previous picture."""
        now = dt_util.utcnow()
        last = self._attr_image_last_updated
        if not force and self._image is not None and last is not None and now - last < SCREENSHOT_MAX_AGE:
            return self._image
        try:
            image = await self._api.get_screenshot()
        except DashError as err:
            LOGGER.warning("Dash screenshot failed: %s", err)
            return self._image
        self._image = image
        self._attr_image_last_updated = now
        return image
