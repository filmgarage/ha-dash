"""Holds the status of one Dash device. The app pushes changes; a refresh asks for it once."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import DashApi, DashError
from .const import AUTH_ERRORS, DOMAIN, LOGGER
from .device import device_info


@dataclass
class DashRuntime:
    """What one set up Dash app needs at runtime."""

    api: DashApi
    coordinator: DashCoordinator


type DashConfigEntry = ConfigEntry[DashRuntime]


class DashCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetches /api/status on demand. The websocket keeps the data up to date between those."""

    config_entry: DashConfigEntry

    def __init__(self, hass: HomeAssistant, api: DashApi, entry: DashConfigEntry) -> None:
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.data[CONF_HOST]}",
            update_interval=None,
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            status = await self.api.get_status()
        except DashError as err:
            if err.code in AUTH_ERRORS:
                raise ConfigEntryAuthFailed(str(err)) from err
            raise UpdateFailed(str(err)) from err
        # The registry gets updated when the app reports a change, such as a new version
        dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.config_entry.entry_id,
            **device_info(self.config_entry, status).as_dict(),
        )
        return status
