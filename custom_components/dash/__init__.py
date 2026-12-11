"""The Dash integration: monitor and control Dash kiosk apps on Android devices."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.typing import ConfigType

from .api import DashApi, DashError
from .const import (
    COMMANDS,
    DOMAIN,
    READ_PATHS,
    SERVICE_COMMAND,
    SERVICE_LOAD_PAGE,
    SERVICE_LOAD_START_PAGE,
    SERVICE_SET_BRIGHTNESS,
    SERVICE_SET_CONFIG,
    SERVICE_SET_START_URL,
    SERVICE_SHOW_MESSAGE,
    SERVICE_SPEAK,
)
from .coordinator import DashConfigEntry, DashCoordinator, DashRuntime
from .device import device_info
from .ws import DashSocket

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CAMERA,
    Platform.IMAGE,
    Platform.LIGHT,
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

ATTR_DEVICE_ID = "device_id"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services once, for all Dash apps."""
    _register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: DashConfigEntry) -> bool:
    """Connect to one Dash app and set up its entities."""
    host, port, password = entry.data[CONF_HOST], entry.data[CONF_PORT], entry.data[CONF_PASSWORD]
    api = DashApi(hass, host, port, password)
    coordinator = DashCoordinator(hass, api, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = DashRuntime(api, coordinator)

    socket = DashSocket(hass, coordinator, host, port, password)
    entry.async_create_background_task(hass, socket.run(), f"{DOMAIN}_websocket")

    # Keep the device link (configuration URL) in step with the current address.
    # A new address reloads the entry: the config flow does that when it stores the address.
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, **device_info(entry, coordinator.data).as_dict()
    )

    _track_default_password(hass, entry, coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DashConfigEntry) -> bool:
    """Unload the entities. The websocket task stops with the entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: DashConfigEntry) -> None:
    """A removed device leaves no repair behind."""
    ir.async_delete_issue(hass, DOMAIN, _default_password_issue(entry))


def _default_password_issue(entry: DashConfigEntry) -> str:
    return f"default_password_{entry.entry_id}"


def _track_default_password(
    hass: HomeAssistant, entry: DashConfigEntry, coordinator: DashCoordinator
) -> None:
    """Shows a repair while the app still uses its default control password, which anyone can look up."""
    issue_id = _default_password_issue(entry)

    @callback
    def _check() -> None:
        if (coordinator.data or {}).get("remotePasswordDefault") is True:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="default_password",
                translation_placeholders={"name": entry.title},
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, issue_id)

    _check()
    entry.async_on_unload(coordinator.async_add_listener(_check))


def _loaded_entries(hass: HomeAssistant) -> dict[str, DashConfigEntry]:
    return {
        entry.entry_id: entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    }


def _targets(hass: HomeAssistant, device_ids: list[str] | None) -> list[tuple[str, DashRuntime]]:
    """The DASH screens to send to: the chosen ones, or all of them when none is chosen."""
    entries = _loaded_entries(hass)
    if not device_ids:
        if not entries:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_screens")
        return [(entry_id, entry.runtime_data) for entry_id, entry in entries.items()]
    registry = dr.async_get(hass)
    targets: list[tuple[str, DashRuntime]] = []
    for device_id in device_ids:
        device = registry.async_get(device_id)
        entry_id = None
        if device is not None:
            for domain, identifier in device.identifiers:
                if domain == DOMAIN:
                    entry_id = identifier
        if entry_id is None or entry_id not in entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="not_a_screen",
                translation_placeholders={"device_id": device_id},
            )
        targets.append((device_id, entries[entry_id].runtime_data))
    return targets


async def _send(
    hass: HomeAssistant,
    call: ServiceCall,
    path: str,
    form: dict[str, str] | None = None,
    method: str = "POST",
) -> dict[str, str]:
    """Sends one request to each target screen. Returns the response text per screen."""
    results: dict[str, str] = {}
    for key, runtime in _targets(hass, call.data.get(ATTR_DEVICE_ID)):
        try:
            body = await runtime.api.request(method, path, form)
        except DashError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="request_failed",
                translation_placeholders={"error": str(err)},
            ) from err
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
    async def handle_command(call: ServiceCall) -> None:
        await _send(hass, call, COMMANDS[call.data["command"]])

    async def handle_set_start_url(call: ServiceCall) -> None:
        await _send(hass, call, "/api/url", {"url": call.data["url"]})

    async def handle_show_message(call: ServiceCall) -> None:
        await _send(hass, call, "/api/message", {"text": call.data["text"]})

    async def handle_speak(call: ServiceCall) -> None:
        await _send(hass, call, "/api/tts", {"text": call.data["text"]})

    async def handle_set_brightness(call: ServiceCall) -> None:
        await _send(hass, call, "/api/brightness", {"value": str(call.data["value"])})

    async def handle_load_page(call: ServiceCall) -> None:
        await _send(hass, call, "/api/load", {"url": call.data["url"]})

    async def handle_load_start_page(call: ServiceCall) -> None:
        await _send(hass, call, "/api/start/load")

    async def handle_set_config(call: ServiceCall) -> dict[str, Any]:
        path = _api_path(call.data["path"])
        method = "GET" if path in READ_PATHS else "POST"
        body = call.data.get("body")
        form = {str(key): str(value) for key, value in body.items()} if body else None
        return await _send(hass, call, path, form, method)

    # Every service can target chosen screens; without a choice it goes to all of them.
    device_ids = {vol.Optional(ATTR_DEVICE_ID): vol.All(cv.ensure_list, [cv.string])}

    services: list[tuple[str, Any, dict[Any, Any]]] = [
        (SERVICE_COMMAND, handle_command, {vol.Required("command"): vol.In(list(COMMANDS))}),
        (SERVICE_SET_START_URL, handle_set_start_url, {vol.Required("url"): cv.url}),
        (SERVICE_SHOW_MESSAGE, handle_show_message, {vol.Required("text"): cv.string}),
        (SERVICE_SPEAK, handle_speak, {vol.Required("text"): cv.string}),
        (
            SERVICE_SET_BRIGHTNESS,
            handle_set_brightness,
            {vol.Required("value"): vol.All(vol.Coerce(int), vol.Range(min=0, max=255))},
        ),
        (SERVICE_LOAD_PAGE, handle_load_page, {vol.Required("url"): cv.url}),
        (SERVICE_LOAD_START_PAGE, handle_load_start_page, {}),
    ]
    for name, handler, fields in services:
        hass.services.async_register(
            DOMAIN, name, handler, schema=vol.Schema({**fields, **device_ids})
        )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_CONFIG,
        handle_set_config,
        schema=vol.Schema(
            {vol.Required("path"): cv.string, vol.Optional("body"): dict, **device_ids}
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
