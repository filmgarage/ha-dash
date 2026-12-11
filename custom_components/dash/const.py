"""Constants for the Dash integration."""

from __future__ import annotations

import logging

DOMAIN = "dash"
LOGGER = logging.getLogger(__package__)

DEFAULT_PORT = 8080

# Errors that mean the password is wrong or missing: Home Assistant asks for a new password.
AUTH_ERRORS = frozenset({"invalid_auth", "no_password"})

# Remote commands and the control API path that runs each one.
COMMANDS: dict[str, str] = {
    "reload": "/api/reload",
    "clear_cache": "/api/cache/clear",
    "load_start": "/api/start/load",
    "screen_on": "/api/screen/on",
    "screen_off": "/api/screen/off",
    "bring_to_foreground": "/api/app/foreground",
    "send_to_background": "/api/app/background",
    "restart_app": "/api/app/restart",
    "android_settings": "/api/android/settings",
}

# Commands that only the Android app has. They get no button on the iOS app.
ANDROID_ONLY_COMMANDS = frozenset({"android_settings"})

SERVICE_COMMAND = "command"
SERVICE_LOAD_PAGE = "load_page"
SERVICE_LOAD_START_PAGE = "load_start_page"
SERVICE_SET_CONFIG = "set_config"

# Paths that only read. Every other path changes something, so it is sent as POST.
READ_PATHS = frozenset({"/api/status", "/api/screenshot", "/api/camera/snapshot"})
SERVICE_SET_START_URL = "set_start_url"
SERVICE_SHOW_MESSAGE = "show_message"
SERVICE_SPEAK = "speak"
SERVICE_SET_BRIGHTNESS = "set_brightness"
