"""Screen brightness as a slider (0 to 255)."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities([DashBrightness(coordinator, entry)])


class DashBrightness(DashEntity, NumberEntity):
    """Screen brightness of the device."""

    _attr_translation_key = "brightness"
    _attr_native_min_value = 0
    _attr_native_max_value = 255
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry) -> None:
        super().__init__(coordinator, entry, "brightness")
        self._attr_entity_registry_enabled_default = False

    @property
    def native_value(self) -> float | None:
        value = self.status.get("screenBrightness")
        if isinstance(value, (int, float)) and value >= 0:
            return float(value)
        return None

    async def async_set_native_value(self, value: float) -> None:
        await self._async_post("/api/brightness", {"value": str(int(value))})
