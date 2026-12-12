"""Current limit of FLO home stations, applied through the charging schedule."""
from __future__ import annotations

import asyncio

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfElectricCurrent
from homeassistant.exceptions import HomeAssistantError

from .api import FloError, schedule_periods
from .entity import FloEntity

MIN_AMPS = 6  # lowest current a J1772 charger may offer


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(FloCurrentLimit(coordinator, uid) for uid in coordinator.data)


class FloCurrentLimit(FloEntity, NumberEntity):
    """Current (A) of the schedule's charging periods. FLO only applies it while the
    schedule is on; paused periods (0 A) are never changed."""

    _attr_translation_key = "current_limit"
    _attr_device_class = NumberDeviceClass.CURRENT
    _attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
    _attr_native_min_value = MIN_AMPS
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "current_limit")

    @property
    def _station(self) -> dict:
        return self.coordinator.data[self._uid]["station"]

    @property
    def native_max_value(self) -> float:
        connectors = (self._station.get("evse") or {}).get("connectors") or [{}]
        return float(connectors[0].get("maxAmperage") or 40)

    @property
    def native_value(self) -> float | None:
        sched = self._station.get("schedule")
        if not isinstance(sched, dict):
            return None
        amps = [p.get("powerOutput") or 0 for p in schedule_periods(sched)]
        return max((a for a in amps if a > 0), default=None)

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    async def async_set_native_value(self, value: float) -> None:
        try:
            await self.coordinator.api.set_schedule(self._uid, amps=int(value))
        except FloError as err:
            raise HomeAssistantError(f"FLO current limit failed: {err}") from err
        await asyncio.sleep(2)
        await self.coordinator.async_request_refresh()
