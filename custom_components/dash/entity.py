"""Shared base for the Dash entities."""

from __future__ import annotations

from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import DashError
from .const import DOMAIN
from .coordinator import DashConfigEntry, DashCoordinator
from .device import device_info


class DashEntity(CoordinatorEntity[DashCoordinator]):
    """An entity that reads its state from the coordinator."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: DashCoordinator, entry: DashConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = device_info(entry, coordinator.data)

    @property
    def status(self) -> dict[str, Any]:
        """The latest status, or an empty dict before the first update."""
        return self.coordinator.data or {}

    async def _async_post(self, path: str, form: dict[str, str] | None = None) -> None:
        """Sends a command to the app and refreshes the state. A failure is shown to the user."""
        try:
            await self.coordinator.api.post(path, form)
        except DashError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="request_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_request_refresh()
