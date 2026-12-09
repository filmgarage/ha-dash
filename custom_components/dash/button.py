"""Buttons that send a remote command to the Dash app."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import COMMANDS
from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(DashButton(coordinator, entry, command) for command in COMMANDS)


class DashButton(DashEntity, ButtonEntity):
    """Runs one remote command when pressed."""

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry, command: str) -> None:
        super().__init__(coordinator, entry, f"button_{command}")
        self._command = command
        self._attr_translation_key = command
        if command in ("screen_on", "screen_off"):
            self._attr_entity_registry_enabled_default = False

    async def async_press(self) -> None:
        await self._async_post(COMMANDS[self._command])
