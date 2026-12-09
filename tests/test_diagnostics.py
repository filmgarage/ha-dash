"""Tests for the DASH diagnostics."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dash.diagnostics import async_get_config_entry_diagnostics
from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("mock_socket")


async def test_diagnostics_redacts_secrets(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await async_get_config_entry_diagnostics(hass, config_entry)
    assert result["entry"]["password"] == "**REDACTED**"
    assert result["entry"]["host"] == "**REDACTED**"
    assert result["status"]["deviceId"] == "**REDACTED**"
    assert result["status"]["macAddress"] == "**REDACTED**"
    assert result["status"]["url"] == "**REDACTED**"
    assert result["status"]["screenName"] == "Hallway"
