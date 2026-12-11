"""Config flow: finds Dash apps on the network, or takes an address typed in by hand."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import DashApi, DashError
from .const import DEFAULT_PORT, DOMAIN, LOGGER

# The control password is typed in a password field, so it is not shown on screen.
PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): cv.port,
        vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
    }
)
STEP_PASSWORD_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR})

KNOWN_ERRORS = {"cannot_connect", "invalid_auth", "no_password"}


class DashConfigFlow(ConfigFlow, domain=DOMAIN):
    """Sets up one Dash app, found by mDNS or entered by hand."""

    VERSION = 1

    def __init__(self) -> None:
        self._host = ""
        self._port = DEFAULT_PORT

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            status, errors = await _try_validate(self.hass, host, port, user_input[CONF_PASSWORD])
            if status is not None:
                return await self._create(status, host, port, user_input[CONF_PASSWORD])

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        """A Dash app announced itself on the network."""
        self._host = discovery_info.host
        self._port = discovery_info.port or DEFAULT_PORT
        device_id = _text(discovery_info.properties.get("id"))

        if device_id:
            await self.async_set_unique_id(device_id)
            # Already set up: if the device got a new address, store it (which reloads the entry) and stop.
            self._abort_if_unique_id_configured(updates={CONF_HOST: self._host, CONF_PORT: self._port})
        else:
            # Older apps announce no id: at least do not offer an address that is already set up.
            self._async_abort_entries_match({CONF_HOST: self._host, CONF_PORT: self._port})

        # The discovery shows as "<name> (<address>)", so two screens can be told apart.
        name = discovery_info.name.removesuffix("." + discovery_info.type) or "DASH"
        self.context["title_placeholders"] = {"name": name, "host": self._host}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Asks for the control password of a device found on the network."""
        errors: dict[str, str] = {}

        if user_input is not None:
            password = user_input[CONF_PASSWORD]
            status, errors = await _try_validate(self.hass, self._host, self._port, password)
            if status is not None:
                return await self._create(status, self._host, self._port, password)

        return self.async_show_form(
            step_id="zeroconf_confirm",
            data_schema=STEP_PASSWORD_SCHEMA,
            errors=errors,
            description_placeholders={"host": self._host},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The app refused the password, usually because it was changed on the device."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            password = user_input[CONF_PASSWORD]
            status, errors = await _try_validate(
                self.hass, entry.data[CONF_HOST], entry.data[CONF_PORT], password
            )
            if status is not None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: password}
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_PASSWORD_SCHEMA,
            errors=errors,
            description_placeholders={"host": entry.data[CONF_HOST]},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address of a device that is already set up."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            status, errors = await _try_validate(self.hass, host, port, entry.data[CONF_PASSWORD])
            if status is not None:
                # The address must still lead to the same device.
                device_id = _text(status.get("deviceId"))
                if device_id:
                    await self.async_set_unique_id(device_id)
                    self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host, CONF_PORT: port}
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT): cv.port,
            }
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or entry.data),
            errors=errors,
        )

    async def _create(
        self, status: dict[str, Any], host: str, port: int, password: str
    ) -> ConfigFlowResult:
        """Creates the entry. The device id from the app is the unique id, so an address change is not a new device."""
        device_id = _text(status.get("deviceId")) or f"{host}:{port}"
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_PORT: port})
        data = {CONF_HOST: host, CONF_PORT: port, CONF_PASSWORD: password}
        # The screen name from the app, so the entry and the device carry the same name.
        title = _text(status.get("screenName")).strip() or f"DASH {host}"
        return self.async_create_entry(title=title, data=data)


async def _try_validate(
    hass: HomeAssistant, host: str, port: int, password: str
) -> tuple[dict[str, Any] | None, dict[str, str]]:
    """Returns the status and no errors, or no status and the errors to show in the form."""
    try:
        status = await DashApi(hass, host, port, password).get_status()
    except DashError as err:
        return None, {"base": err.code if err.code in KNOWN_ERRORS else "cannot_connect"}
    except Exception:  # noqa: BLE001
        LOGGER.exception("Unexpected error while connecting to DASH at %s:%s", host, port)
        return None, {"base": "unknown"}
    return status, {}


def _text(value: Any) -> str:
    """Zeroconf values can arrive as bytes; this returns them as text."""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value if isinstance(value, str) else ""
