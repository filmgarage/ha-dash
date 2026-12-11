"""Buttons that send a remote command to the Dash app."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ANDROID_ONLY_COMMANDS, COMMANDS
from .coordinator import DashConfigEntry, DashCoordinator
from .entity import ANDROID, DashEntity, platform_of

# The buttons in the Controls section. Every other command goes to Configuration.
# Screen On and Screen Off stay in Controls, but are disabled by default.
CONTROL_COMMANDS = frozenset({"load_start", "screen_on", "screen_off"})

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    on_android = platform_of(coordinator.data or {}) == ANDROID
    async_add_entities(
        DashButton(coordinator, entry, command)
        for command in COMMANDS
        if on_android or command not in ANDROID_ONLY_COMMANDS
    )


class DashButton(DashEntity, ButtonEntity):
    """Runs one remote command when pressed."""

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry, command: str) -> None:
        super().__init__(coordinator, entry, f"button_{command}")
        self._command = command
        self._attr_translation_key = command
        if command not in CONTROL_COMMANDS:
            self._attr_entity_category = EntityCategory.CONFIG
        if command in ("screen_on", "screen_off"):
            self._attr_entity_registry_enabled_default = False

    async def async_press(self) -> None:
        await self._async_post(COMMANDS[self._command])
