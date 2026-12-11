"""Tests for setting up DASH, its services, and the errors of entity actions."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.dash.api import DashError
from custom_components.dash.const import DOMAIN
from custom_components.dash.ws import DashSocket
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

pytestmark = pytest.mark.usefixtures("mock_socket")


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _device(hass: HomeAssistant, entry: MockConfigEntry) -> dr.DeviceEntry:
    registry = dr.async_get(hass)
    [device] = dr.async_entries_for_config_entry(registry, entry.entry_id)
    return device


def _entity_id(hass: HomeAssistant, entry: MockConfigEntry, domain: str, key: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}")
    assert entity_id is not None
    return entity_id


async def test_setup_and_unload(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.runtime_data.coordinator.data["screenName"] == "Hallway"

    device = _device(hass, config_entry)
    assert device.name == "Hallway"

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_setup_wrong_password_starts_reauth(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    mock_api.get_status.side_effect = DashError("invalid_auth")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_setup_not_reachable_retries(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    mock_api.get_status.side_effect = DashError("cannot_connect")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_service_targets_chosen_screen(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    """Services that used to go to every screen now accept a device_id."""
    other = MockConfigEntry(
        domain=DOMAIN,
        unique_id="other",
        data={CONF_HOST: "192.168.1.51", CONF_PORT: 8080, CONF_PASSWORD: "x"},
    )
    await _setup(hass, config_entry)
    await _setup(hass, other)
    device = _device(hass, config_entry)

    # Both entries share the one mock API, so count the calls.
    await hass.services.async_call(
        DOMAIN, "show_message", {"text": "Hi", "device_id": device.id}, blocking=True
    )
    assert mock_api.request.await_count == 1
    mock_api.request.assert_awaited_with("POST", "/api/message", {"text": "Hi"})

    mock_api.request.reset_mock()
    await hass.services.async_call(DOMAIN, "show_message", {"text": "Hi"}, blocking=True)
    assert mock_api.request.await_count == 2


async def test_service_unknown_device(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    await _setup(hass, config_entry)
    with pytest.raises(ServiceValidationError) as exc:
        await hass.services.async_call(
            DOMAIN, "speak", {"text": "Hi", "device_id": "nope"}, blocking=True
        )
    assert exc.value.translation_key == "not_a_screen"


async def test_service_request_failed(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    await _setup(hass, config_entry)
    mock_api.request.side_effect = DashError("cannot_connect")
    with pytest.raises(HomeAssistantError) as exc:
        await hass.services.async_call(DOMAIN, "command", {"command": "reload"}, blocking=True)
    assert exc.value.translation_key == "request_failed"


async def test_set_config_returns_response(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    await _setup(hass, config_entry)
    response = await hass.services.async_call(
        DOMAIN, "set_config", {"path": "status"}, blocking=True, return_response=True
    )
    mock_api.request.assert_awaited_with("GET", "/api/status", None)
    assert response == {config_entry.entry_id: '{"ok":true}'}


@pytest.mark.parametrize(
    ("domain", "key", "service", "data"),
    [
        ("button", "button_reload", "press", {}),
        ("number", "brightness", "set_value", {"value": 10}),
        ("text", "start_url", "set_value", {"value": "https://example.com"}),
        ("light", "screen_light", "turn_off", {}),
    ],
)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_entity_action_failure(
    hass: HomeAssistant,
    mock_api: AsyncMock,
    config_entry: MockConfigEntry,
    domain: str,
    key: str,
    service: str,
    data: dict,
) -> None:
    """A failed command is shown as a Home Assistant error, not an unhandled exception."""
    await _setup(hass, config_entry)
    mock_api.post.side_effect = DashError("cannot_connect")
    entity_id = _entity_id(hass, config_entry, domain, key)
    with pytest.raises(HomeAssistantError) as exc:
        await hass.services.async_call(
            domain, service, {"entity_id": entity_id, **data}, blocking=True
        )
    assert exc.value.translation_key == "request_failed"


async def test_text_rejects_non_web_address(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    await _setup(hass, config_entry)
    entity_id = _entity_id(hass, config_entry, "text", "start_url")
    with pytest.raises(ServiceValidationError) as exc:
        await hass.services.async_call(
            "text", "set_value", {"entity_id": entity_id, "value": "file:///etc"}, blocking=True
        )
    assert exc.value.translation_key == "invalid_url"
    mock_api.post.assert_not_awaited()


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_websocket_loss_makes_entities_unavailable(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data.coordinator
    socket = DashSocket(hass, coordinator, "192.168.1.50", 8080, "secret")
    entity_id = _entity_id(hass, config_entry, "number", "brightness")
    assert hass.states.get(entity_id).state == "120.0"

    socket._set_unavailable("test")
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE

    socket._handle('{"screenBrightness": 30}')
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "30.0"


async def test_default_password_repair(
    hass: HomeAssistant, mock_api: AsyncMock, config_entry: MockConfigEntry
) -> None:
    """A repair shows while the app uses its default password, and goes once it is changed."""
    mock_api.get_status.return_value = {"screenName": "Hallway", "remotePasswordDefault": True}
    await _setup(hass, config_entry)
    issues = ir.async_get(hass)
    issue_id = f"default_password_{config_entry.entry_id}"
    assert issues.async_get_issue(DOMAIN, issue_id) is not None

    socket = DashSocket(hass, config_entry.runtime_data.coordinator, "192.168.1.50", 8080, "x")
    socket._handle('{"remotePasswordDefault": false}')
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, issue_id) is None

    socket._handle('{"remotePasswordDefault": true}')
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, issue_id) is not None

    assert await hass.config_entries.async_remove(config_entry.entry_id)
    assert issues.async_get_issue(DOMAIN, issue_id) is None
