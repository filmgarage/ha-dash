"""Yes/no values of the Dash status, such as the charger and the permissions."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class DashBinarySensorDescription(BinarySensorEntityDescription):
    """A binary sensor with the name of its field in the status JSON."""

    data_key: str
    invert: bool = False


BINARY_SENSORS: tuple[DashBinarySensorDescription, ...] = (
    DashBinarySensorDescription(
        key="default_password",
        translation_key="default_password",
        data_key="remotePasswordDefault",
        device_class=BinarySensorDeviceClass.SAFETY,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    DashBinarySensorDescription(
        key="plugged_in",
        translation_key="plugged_in",
        data_key="pluggedIn",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        entity_registry_enabled_default=False,
    ),
    DashBinarySensorDescription(
        key="battery_low",
        translation_key="battery_low",
        data_key="batteryLow",
        device_class=BinarySensorDeviceClass.BATTERY,
        entity_registry_enabled_default=False,
    ),
    DashBinarySensorDescription(
        key="battery_full",
        translation_key="battery_full",
        data_key="batteryFull",
        entity_registry_enabled_default=False,
    ),
    DashBinarySensorDescription(
        key="power_save_mode",
        translation_key="power_save_mode",
        data_key="powerSaveMode",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    DashBinarySensorDescription(
        key="wifi_connected",
        translation_key="wifi_connected",
        data_key="wifiConnected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    DashBinarySensorDescription(
        key="device_admin",
        translation_key="device_admin",
        data_key="deviceAdmin",
        device_class=BinarySensorDeviceClass.PROBLEM,
        invert=True,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    DashBinarySensorDescription(
        key="overlay_permission",
        translation_key="overlay_permission",
        data_key="overlayPermission",
        device_class=BinarySensorDeviceClass.PROBLEM,
        invert=True,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    DashBinarySensorDescription(
        key="write_settings_permission",
        translation_key="write_settings_permission",
        data_key="writeSettingsPermission",
        device_class=BinarySensorDeviceClass.PROBLEM,
        invert=True,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    DashBinarySensorDescription(
        key="remote_password_set",
        translation_key="remote_password_set",
        data_key="remotePasswordSet",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    DashBinarySensorDescription(
        key="default_home_app",
        translation_key="default_home_app",
        data_key="defaultHomeApp",
        device_class=BinarySensorDeviceClass.PROBLEM,
        invert=True,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    DashBinarySensorDescription(
        key="speech_ready",
        translation_key="speech_ready",
        data_key="speechReady",
        device_class=BinarySensorDeviceClass.PROBLEM,
        invert=True,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(DashBinarySensor(coordinator, entry, desc) for desc in BINARY_SENSORS)


class DashBinarySensor(DashEntity, BinarySensorEntity):
    """One yes/no value of the Dash status."""

    entity_description: DashBinarySensorDescription

    def __init__(
        self,
        coordinator: DashCoordinator,
        entry: DashConfigEntry,
        description: DashBinarySensorDescription,
    ) -> None:
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        value = self.status.get(self.entity_description.data_key)
        if value is None:
            return None
        return (not value) if self.entity_description.invert else bool(value)
