"""The Dash integration: monitor and control Dash kiosk apps on Frameo photo frames."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .api import DashApi, DashError
from .const import (
    READ_PATHS,
    COMMANDS,
    CONF_PASSWORD,
    DOMAIN,
    SERVICE_COMMAND,
    SERVICE_LOAD_PAGE,
    SERVICE_LOAD_START_PAGE,
    SERVICE_SET_CONFIG,
    SERVICE_SET_BRIGHTNESS,
    SERVICE_SET_START_URL,
    SERVICE_SHOW_MESSAGE,
    SERVICE_SPEAK,
)
from .coordinator import DashCoordinator
from .device import device_info

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.IMAGE,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.TEXT,
    Platform.UPDATE,
]


@dataclass
class DashRuntime:
    """What one set up Dash app needs at runtime."""

    api: DashApi
    coordinator: DashCoordinator


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Register the services once, for all Dash apps."""
    hass.data.setdefault(DOMAIN, {})
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    api = DashApi(hass, entry.data[CONF_HOST], entry.data[CONF_PORT], entry.data[CONF_PASSWORD])
    coordinator = DashCoordinator(hass, api, entry)
    await coordinator.async_config_entry_first_refresh()
    hass.data[DOMAIN][entry.entry_id] = DashRuntime(api, coordinator)

    # Keep the device link (configuration URL) in step with the current address.
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, **device_info(entry, coordinator.data)
    )
    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_entry_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reloads the entry when the address changed, so the device link and the connection use the new one."""
    runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if runtime is None:
        return
    if runtime.api.address != (entry.data[CONF_HOST], entry.data[CONF_PORT]):
        await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded


async def _targets(hass: HomeAssistant, device_ids: list[str] | None) -> list[tuple[str, DashRuntime]]:
    """The DASH screens to send to: the chosen ones, or all of them when none is chosen."""
    runtimes: dict[str, DashRuntime] = hass.data.get(DOMAIN, {})
    if not device_ids:
        if not runtimes:
            raise HomeAssistantError("No DASH screen is set up in Home Assistant")
        return list(runtimes.items())
    registry = dr.async_get(hass)
    targets: list[tuple[str, DashRuntime]] = []
    for device_id in device_ids:
        device = registry.async_get(device_id)
        entry_id = None
        if device is not None:
            for domain, identifier in device.identifiers:
                if domain == DOMAIN:
                    entry_id = identifier
        if entry_id is None or entry_id not in runtimes:
            raise ServiceValidationError(f"Device {device_id} is not a DASH screen")
        targets.append((device_id, runtimes[entry_id]))
    return targets


async def _send(
    hass: HomeAssistant,
    device_ids: list[str] | None,
    path: str,
    form: dict[str, str] | None = None,
    method: str = "POST",
) -> dict[str, str]:
    """Sends one request to each target screen. Returns the response text per screen."""
    results: dict[str, str] = {}
    for key, runtime in await _targets(hass, device_ids):
        try:
            body = await runtime.api.request(method, path, form)
        except DashError as err:
            raise HomeAssistantError(f"DASH request failed: {err}") from err
        results[key] = body.decode("utf-8", "replace")
        await runtime.coordinator.async_request_refresh()
    return results


def _api_path(value: str) -> str:
    """Accepts 'reload', '/reload' or '/api/reload' and returns '/api/reload'."""
    path = value.strip()
    if not path.startswith("/"):
        path = "/api/" + path
    elif not path.startswith("/api/"):
        path = "/api" + path
    return path


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_COMMAND):
        return

    async def handle_command(call: ServiceCall) -> None:
        await _send(hass, None, COMMANDS[call.data["command"]])

    async def handle_set_start_url(call: ServiceCall) -> None:
        await _send(hass, None, "/api/url", {"url": call.data["url"]})

    async def handle_show_message(call: ServiceCall) -> None:
        await _send(hass, None, "/api/message", {"text": call.data["text"]})

    async def handle_speak(call: ServiceCall) -> None:
        await _send(hass, None, "/api/tts", {"text": call.data["text"]})

    async def handle_set_brightness(call: ServiceCall) -> None:
        await _send(hass, None, "/api/brightness", {"value": str(call.data["value"])})

    async def handle_load_page(call: ServiceCall) -> None:
        await _send(hass, call.data.get("device_id"), "/api/load", {"url": call.data["url"]})

    async def handle_load_start_page(call: ServiceCall) -> None:
        await _send(hass, call.data.get("device_id"), "/api/start/load")

    async def handle_set_config(call: ServiceCall) -> dict[str, str]:
        path = _api_path(call.data["path"])
        method = "GET" if path in READ_PATHS else "POST"
        body = call.data.get("body")
        form = {str(key): str(value) for key, value in body.items()} if body else None
        return await _send(hass, call.data.get("device_id"), path, form, method)

    device_ids = {vol.Optional("device_id"): vol.All(cv.ensure_list, [cv.string])}

    hass.services.async_register(
        DOMAIN,
        SERVICE_COMMAND,
        handle_command,
        schema=vol.Schema({vol.Required("command"): vol.In(list(COMMANDS))}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_START_URL,
        handle_set_start_url,
        schema=vol.Schema({vol.Required("url"): cv.url}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SHOW_MESSAGE,
        handle_show_message,
        schema=vol.Schema({vol.Required("text"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SPEAK,
        handle_speak,
        schema=vol.Schema({vol.Required("text"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_BRIGHTNESS,
        handle_set_brightness,
        schema=vol.Schema({vol.Required("value"): vol.All(vol.Coerce(int), vol.Range(min=0, max=255))}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_LOAD_PAGE,
        handle_load_page,
        schema=vol.Schema({vol.Required("url"): cv.url, **device_ids}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_LOAD_START_PAGE,
        handle_load_start_page,
        schema=vol.Schema({**device_ids}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_CONFIG,
        handle_set_config,
        schema=vol.Schema(
            {
                vol.Required("path"): cv.string,
                vol.Optional("body"): dict,
                **device_ids,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
