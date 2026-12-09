"""Fixtures for the DASH tests: a fake app on the other end of DashApi."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dash.const import DOMAIN
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT

DEVICE_ID = "a1b2c3d4"
HOST = "192.168.1.50"
PORT = 8080
PASSWORD = "secret"

STATUS: dict[str, Any] = {
    "deviceId": DEVICE_ID,
    "screenName": "Hallway",
    "manufacturer": "Lenovo",
    "model": "Tab M10",
    "appVersion": "0.2.0",
    "macAddress": "aa:bb:cc:dd:ee:ff",
    "url": "https://dash.example.local/?token=abc",
    "screenOn": True,
    "screenBrightness": 120,
    "batteryLevel": 80,
    "remotePasswordDefault": False,
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load custom_components/dash in every test."""


@pytest.fixture
def mock_api() -> Generator[AsyncMock]:
    """The DASH app: every DashApi in the integration and the config flow talks to this mock."""
    with (
        patch("custom_components.dash.DashApi", autospec=True) as api_cls,
        patch("custom_components.dash.config_flow.DashApi", new=api_cls),
    ):
        api = api_cls.return_value
        api.address = (HOST, PORT)
        api.get_status.return_value = dict(STATUS)
        api.request.return_value = b'{"ok":true}'
        yield api


@pytest.fixture
def mock_socket() -> Generator[AsyncMock]:
    """The websocket does nothing, so tests control the state through the status."""
    with patch("custom_components.dash.ws.DashSocket.run", new_callable=AsyncMock) as run:
        yield run


@pytest.fixture
def config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=f"Dash {HOST}",
        unique_id=DEVICE_ID,
        data={CONF_HOST: HOST, CONF_PORT: PORT, CONF_PASSWORD: PASSWORD},
    )
