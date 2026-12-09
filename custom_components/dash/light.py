"""The screen of the device as a light: on and off, with brightness. Works with Adaptive Lighting."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ColorMode,
    LightEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import COMMANDS
from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

MAX_BRIGHTNESS = 255

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities([DashScreenLight(coordinator, entry)])


class DashScreenLight(DashEntity, LightEntity):
    """The screen of the device. Off puts the screen off and keeps the brightness."""

    _attr_translation_key = "screen"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry) -> None:
        super().__init__(coordinator, entry, "screen_light")

    @property
    def is_on(self) -> bool | None:
        value = self.status.get("screenOn")
        return value if isinstance(value, bool) else None

    @property
    def brightness(self) -> int | None:
        value = self.status.get("screenBrightness")
        if isinstance(value, (int, float)) and value >= 0:
            return min(int(value), MAX_BRIGHTNESS)
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Wakes the screen and sets the brightness when one is given."""
        if ATTR_BRIGHTNESS in kwargs:
            level = kwargs[ATTR_BRIGHTNESS]
        elif not self.brightness:
            # Nothing set before, so use full brightness instead of a black screen.
            level = MAX_BRIGHTNESS
        else:
            level = None
        await self._async_post(COMMANDS["screen_on"])
        if level is not None:
            await self._async_post("/api/brightness", {"value": str(int(level))})

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turns the screen off. The brightness setting stays as it was."""
        await self._async_post(COMMANDS["screen_off"])
