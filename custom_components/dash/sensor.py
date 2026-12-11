"""Sensors with the values of the Dash status."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    DEGREE,
    PERCENTAGE,
    EntityCategory,
    UnitOfInformation,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import DashConfigEntry, DashCoordinator
from .entity import ALL_PLATFORMS, ANDROID, IOS, DashEntity, is_available

# The iOS thermal states, in the order of ProcessInfo.ThermalState.
THERMAL_STATES = ("nominal", "fair", "serious", "critical")

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class DashSensorDescription(SensorEntityDescription):
    """A sensor with the name of its field in the status JSON."""

    data_key: str = ""
    # The platforms that have this value: "android", "ios" or both.
    platforms: tuple[str, ...] = ALL_PLATFORMS
    # Only added when the app reports this capability, for example "camera" on iOS.
    capability: str | None = None
    # For values that are not a plain field: computes the state from the whole status.
    value_fn: Callable[[dict[str, Any]], Any] | None = None
    # Extra attributes shown with the state.
    attributes_fn: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _thermal_state(status: dict[str, Any]) -> str | None:
    value = status.get("thermalState")
    if isinstance(value, int) and 0 <= value < len(THERMAL_STATES):
        return THERMAL_STATES[value]
    return None


def _tilt(status: dict[str, Any]) -> float | None:
    attitude = status.get("attitude")
    if isinstance(attitude, list) and len(attitude) == 3:
        return round(math.degrees(attitude[0]), 1)
    return None


def _tilt_attributes(status: dict[str, Any]) -> dict[str, Any]:
    attitude = status.get("attitude")
    if isinstance(attitude, list) and len(attitude) == 3:
        return {"roll": round(math.degrees(attitude[1]), 1), "yaw": round(math.degrees(attitude[2]), 1)}
    return {}


def _acceleration(status: dict[str, Any]) -> float | None:
    vector = status.get("acceleration")
    if isinstance(vector, list) and len(vector) == 3:
        return round(math.sqrt(sum(part * part for part in vector)), 3)
    return None


def _acceleration_attributes(status: dict[str, Any]) -> dict[str, Any]:
    vector = status.get("acceleration")
    if isinstance(vector, list) and len(vector) == 3:
        return {"x": round(vector[0], 3), "y": round(vector[1], 3), "z": round(vector[2], 3)}
    return {}


def _last_motion(status: dict[str, Any]) -> Any:
    value = status.get("cameraMotionAt")
    return dt_util.parse_datetime(value) if isinstance(value, str) and value else None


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
        platforms=(ANDROID,),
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
        platforms=(ANDROID,),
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
        platforms=(ANDROID,),
    ),
    DashSensorDescription(
        key="thermal_state",
        translation_key="thermal_state",
        data_key="thermalState",
        device_class=SensorDeviceClass.ENUM,
        options=list(THERMAL_STATES),
        value_fn=_thermal_state,
        platforms=(IOS,),
    ),
    DashSensorDescription(
        key="audio_state",
        translation_key="audio_state",
        data_key="audioState",
        platforms=(IOS,),
    ),
    DashSensorDescription(
        key="tilt",
        translation_key="tilt",
        native_unit_of_measurement=DEGREE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_tilt,
        attributes_fn=_tilt_attributes,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        platforms=(IOS,),
        capability="motion",
    ),
    DashSensorDescription(
        key="acceleration",
        translation_key="acceleration",
        native_unit_of_measurement="g",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_acceleration,
        attributes_fn=_acceleration_attributes,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        platforms=(IOS,),
        capability="motion",
    ),
    DashSensorDescription(
        key="last_motion",
        translation_key="last_motion",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_last_motion,
        platforms=(IOS,),
        capability="camera",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: DashConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.coordinator
    status = coordinator.data or {}
    async_add_entities(
        DashSensor(coordinator, entry, desc)
        for desc in SENSORS
        if is_available(status, desc.platforms, desc.capability)
    )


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
    def native_value(self) -> Any:
        if self.entity_description.value_fn is not None:
            return self.entity_description.value_fn(self.status)
        value = self.status.get(self.entity_description.data_key)
        # A Home Assistant state holds at most 255 characters; longer addresses are cut short
        return value[:255] if isinstance(value, str) else value

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.status)
