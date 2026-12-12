"""Sensors for FLO home chargers."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass,
)
from homeassistant.const import (
    UnitOfElectricCurrent, UnitOfElectricPotential, UnitOfEnergy, UnitOfPower, UnitOfTime,
)
from .entity import FloEntity

CURRENCY = "CAD"  # shortcut: API_URL is the Canada endpoint only; read cost.currency if another region is added


@dataclass(frozen=True, kw_only=True)
class FloSensorDescription(SensorEntityDescription):
    value: Callable[[dict[str, Any]], Any]


def _s(d):  # live session, may be None
    return d.get("session") or {}


def _power(d):
    s = _s(d)
    return round(s["amperage"] * s["voltage"]) if s.get("amperage") is not None and s.get("voltage") else None


def _wh_to_kwh(v):
    return None if v is None else round(v / 1000, 3)


SENSORS: tuple[FloSensorDescription, ...] = (
    # evse.status was stale ("Charging" with the car done); the session state is live.
    FloSensorDescription(key="status", translation_key="status",
                         value=lambda d: _s(d).get("sessionState") or d["station"]["evse"]["status"]),
    FloSensorDescription(key="evse_status", translation_key="evse_status", entity_registry_enabled_default=False,
                         value=lambda d: d["station"]["evse"]["status"]),
    FloSensorDescription(key="connection", translation_key="connection",
                         value=lambda d: d["station"]["connectionStatus"]),
    FloSensorDescription(key="power", translation_key="power", device_class=SensorDeviceClass.POWER,
                         native_unit_of_measurement=UnitOfPower.WATT,
                         state_class=SensorStateClass.MEASUREMENT, value=_power),
    FloSensorDescription(key="current", translation_key="current", device_class=SensorDeviceClass.CURRENT,
                         native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
                         state_class=SensorStateClass.MEASUREMENT, value=lambda d: _s(d).get("amperage")),
    FloSensorDescription(key="current_offer", translation_key="current_offer", device_class=SensorDeviceClass.CURRENT,
                         native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
                         value=lambda d: _s(d).get("amperageOffer")),
    FloSensorDescription(key="voltage", translation_key="voltage", device_class=SensorDeviceClass.VOLTAGE,
                         native_unit_of_measurement=UnitOfElectricPotential.VOLT,
                         state_class=SensorStateClass.MEASUREMENT, value=lambda d: _s(d).get("voltage")),
    FloSensorDescription(key="reward_program", translation_key="reward_program",
                         value=lambda d: None if d.get("reward_enrolled") is None
                         else ("enrolled" if d["reward_enrolled"] else "not enrolled")),
    FloSensorDescription(key="session_energy", translation_key="session_energy", device_class=SensorDeviceClass.ENERGY,
                         native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
                         state_class=SensorStateClass.TOTAL_INCREASING,
                         value=lambda d: _wh_to_kwh(_s(d).get("energyTransferredWh"))),
    FloSensorDescription(key="session_cost", translation_key="session_cost", device_class=SensorDeviceClass.MONETARY,
                         native_unit_of_measurement=CURRENCY,
                         value=lambda d: (_s(d).get("cost") or {}).get("estimatedCost")),
    FloSensorDescription(key="session_duration", translation_key="session_duration",
                         device_class=SensorDeviceClass.DURATION, native_unit_of_measurement=UnitOfTime.MINUTES,
                         value=lambda d: None if _s(d).get("durationMs") is None else round(_s(d)["durationMs"] / 60000)),
    FloSensorDescription(key="energy_31d", translation_key="energy_31d", device_class=SensorDeviceClass.ENERGY,
                         native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
                         value=lambda d: _wh_to_kwh((d.get("summary") or {}).get("energyTransferredWh"))),
    FloSensorDescription(key="cost_31d", translation_key="cost_31d", device_class=SensorDeviceClass.MONETARY,
                         native_unit_of_measurement=CURRENCY,
                         value=lambda d: (d.get("summary") or {}).get("energyCost")),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(FloSensor(coordinator, uid, desc) for uid in coordinator.data for desc in SENSORS)


class FloSensor(FloEntity, SensorEntity):
    entity_description: FloSensorDescription

    def __init__(self, coordinator, uid, description):
        super().__init__(coordinator, uid, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        try:
            return self.entity_description.value(self.coordinator.data[self._uid])
        except (KeyError, TypeError):
            return None
