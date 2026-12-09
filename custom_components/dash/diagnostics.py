"""Diagnostics for a Dash device: the settings and the latest status, without secrets."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import DashConfigEntry

# The password and anything that identifies the device or the network it is on.
TO_REDACT = {
    CONF_PASSWORD,
    CONF_HOST,
    "deviceId",
    "macAddress",
    "ipAddress",
    "ssid",
    "url",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: DashConfigEntry
) -> dict[str, Any]:
    """Return the entry data and the latest status of the app."""
    coordinator = entry.runtime_data.coordinator
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "status": async_redact_data(coordinator.data or {}, TO_REDACT),
    }
