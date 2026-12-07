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
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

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
    FloSensorDescription(key="status", name="Status",
                         value=lambda d: _s(d).get("sessionState") or d["station"]["evse"]["status"]),
    FloSensorDescription(key="evse_status", name="EVSE status (raw)", entity_registry_enabled_default=False,
                         value=lambda d: d["station"]["evse"]["status"]),
    FloSensorDescription(key="connection", name="Connection",
                         value=lambda d: d["station"]["connectionStatus"]),
    FloSensorDescription(key="power", name="Power", device_class=SensorDeviceClass.POWER,
                         native_unit_of_measurement=UnitOfPower.WATT,
                         state_class=SensorStateClass.MEASUREMENT, value=_power),
    FloSensorDescription(key="current", name="Current", device_class=SensorDeviceClass.CURRENT,
                         native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
                         state_class=SensorStateClass.MEASUREMENT, value=lambda d: _s(d).get("amperage")),
    FloSensorDescription(key="current_offer", name="Current offered", device_class=SensorDeviceClass.CURRENT,
                         native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
                         value=lambda d: _s(d).get("amperageOffer")),
    FloSensorDescription(key="voltage", name="Voltage", device_class=SensorDeviceClass.VOLTAGE,
                         native_unit_of_measurement=UnitOfElectricPotential.VOLT,
                         state_class=SensorStateClass.MEASUREMENT, value=lambda d: _s(d).get("voltage")),
    FloSensorDescription(key="reward_program", name="Reward program",
                         value=lambda d: None if d.get("reward_enrolled") is None
                         else ("enrolled" if d["reward_enrolled"] else "not enrolled")),
    FloSensorDescription(key="session_energy", name="Session energy", device_class=SensorDeviceClass.ENERGY,
                         native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
                         state_class=SensorStateClass.TOTAL_INCREASING,
                         value=lambda d: _wh_to_kwh(_s(d).get("energyTransferredWh"))),
    FloSensorDescription(key="session_cost", name="Session cost", device_class=SensorDeviceClass.MONETARY,
                         native_unit_of_measurement=CURRENCY,
                         value=lambda d: (_s(d).get("cost") or {}).get("estimatedCost")),
    FloSensorDescription(key="session_duration", name="Session duration",
                         device_class=SensorDeviceClass.DURATION, native_unit_of_measurement=UnitOfTime.MINUTES,
                         value=lambda d: None if _s(d).get("durationMs") is None else round(_s(d)["durationMs"] / 60000)),
    FloSensorDescription(key="energy_31d", name="Energy last 31 days", device_class=SensorDeviceClass.ENERGY,
                         native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
                         value=lambda d: _wh_to_kwh((d.get("summary") or {}).get("energyTransferredWh"))),
    FloSensorDescription(key="cost_31d", name="Cost last 31 days", device_class=SensorDeviceClass.MONETARY,
                         native_unit_of_measurement=CURRENCY,
                         value=lambda d: (d.get("summary") or {}).get("energyCost")),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(FloSensor(coordinator, uid, desc) for uid in coordinator.data for desc in SENSORS)


class FloSensor(CoordinatorEntity, SensorEntity):
    entity_description: FloSensorDescription
    _attr_has_entity_name = True

    def __init__(self, coordinator, uid, description):
        super().__init__(coordinator)
        self._uid = uid
        self.entity_description = description
        self._attr_unique_id = f"{uid}_{description.key}"
        st = coordinator.data[uid]["station"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)}, manufacturer=st.get("vendor") or "FLO",
            model=st.get("model"), name=(st.get("stationPreferences") or {}).get("nickname") or st.get("model"),
            sw_version=st.get("firmwareVersion"),
        )

    @property
    def available(self) -> bool:
        return super().available and self._uid in self.coordinator.data

    @property
    def native_value(self):
        data = self.coordinator.data.get(self._uid)
        if data is None:
            return None
        try:
            return self.entity_description.value(data)
        except (KeyError, TypeError):
            return None
