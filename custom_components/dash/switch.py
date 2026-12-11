"""The web interface of the app as a switch: on and off, to turn the control page on the device off."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    # Only apps that report the setting get the switch.
    if "webuiEnabled" in (coordinator.data or {}):
        async_add_entities([DashWebUiSwitch(coordinator, entry)])


class DashWebUiSwitch(DashEntity, SwitchEntity):
    """The control page in the browser. Off means the app does not serve it; the API keeps working."""

    _attr_translation_key = "webui"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry) -> None:
        super().__init__(coordinator, entry, "webui")

    @property
    def is_on(self) -> bool | None:
        value = self.status.get("webuiEnabled")
        return value if isinstance(value, bool) else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_post("/api/webui", {"enabled": "true"})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_post("/api/webui", {"enabled": "false"})
