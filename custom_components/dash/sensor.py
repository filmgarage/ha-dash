"""Sensors with the values of the Dash status."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfInformation,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DashConfigEntry, DashCoordinator
from .entity import DashEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class DashSensorDescription(SensorEntityDescription):
    """A sensor with the name of its field in the status JSON."""

    data_key: str


SENSORS: tuple[DashSensorDescription, ...] = (
    DashSensorDescription(
        key="battery_level",
        translation_key="battery_level",
        data_key="batteryLevel",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
    ),
    DashSensorDescription(
        key="battery_temperature",
        translation_key="battery_temperature",
        data_key="batteryTemperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    DashSensorDescription(
        key="free_memory",
        translation_key="free_memory",
        data_key="freeMemory",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.MEGABYTES,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    DashSensorDescription(
        key="total_memory",
        translation_key="total_memory",
        data_key="totalMemory",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.MEGABYTES,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    DashSensorDescription(
        key="internal_storage_free",
        translation_key="internal_storage_free",
        data_key="internalStorageFreeSpace",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.MEGABYTES,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    DashSensorDescription(
        key="internal_storage_total",
        translation_key="internal_storage_total",
        data_key="internalStorageTotalSpace",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.MEGABYTES,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    DashSensorDescription(
        key="screen_orientation",
        translation_key="screen_orientation",
        data_key="screenOrientation",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    async_add_entities(DashSensor(coordinator, entry, desc) for desc in SENSORS)


class DashSensor(DashEntity, SensorEntity):
    """One value of the Dash status."""

    entity_description: DashSensorDescription

    def __init__(
        self,
        coordinator: DashCoordinator,
        entry: DashConfigEntry,
        description: DashSensorDescription,
    ) -> None:
        super().__init__(coordinator, entry, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> str | int | float | None:
        value = self.status.get(self.entity_description.data_key)
        # A Home Assistant state holds at most 255 characters; longer addresses are cut short
        return value[:255] if isinstance(value, str) else value
