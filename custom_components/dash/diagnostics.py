"""Diagnostics for a Dash device: the settings and the latest status, without secrets."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import DashConfigEntry

# The passwords and anything that identifies the device, the network it is on or what it shows.
TO_REDACT = {
    CONF_PASSWORD,
    CONF_HOST,
    "defaultPassword",
    "deviceId",
    "macAddress",
    "ipAddress",
    "ssid",
    "url",
    "currentURL",
    "startUrl",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: DashConfigEntry
) -> dict[str, Any]:
    """Return the entry data, the app and the latest status."""
    coordinator = entry.runtime_data.coordinator
    status = coordinator.data or {}
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "app": {
            "platform": status.get("platform", "android"),
            "appVersion": status.get("appVersion"),
            "build": status.get("build"),
            "osVersion": status.get("osVersion"),
            "model": status.get("model"),
        },
        "capabilities": status.get("capabilities", []),
        "status": async_redact_data(status, TO_REDACT),
    }
