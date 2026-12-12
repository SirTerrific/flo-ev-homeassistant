"""Switches for FLO home stations: Restrict access, charging schedule, charging."""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError

from .api import FloError
from .entity import FloEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(
        cls(coordinator, uid)
        for uid in coordinator.data
        for cls in (FloRestrictedAccessSwitch, FloScheduleSwitch, FloChargingSwitch)
    )


class _FloSwitch(FloEntity, SwitchEntity):
    _key: str
    _delay = 2  # seconds FLO needs before a new poll shows the change

    def __init__(self, coordinator, uid: str) -> None:
        super().__init__(coordinator, uid, self._key)
        self._attr_translation_key = self._key

    @property
    def _station(self) -> dict:
        return self.coordinator.data[self._uid]["station"]

    async def _run(self, command: Awaitable[None]) -> None:
        try:
            await command
        except FloError as err:
            raise HomeAssistantError(f"FLO {self._key} failed: {err}") from err
        await asyncio.sleep(self._delay)
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._run(self._set(True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._run(self._set(False))

    def _set(self, value: bool) -> Awaitable[None]:  # pragma: no cover - every switch overrides it
        raise NotImplementedError


class FloRestrictedAccessSwitch(_FloSwitch):
    """On = only the owner can use the station (the app's "Restrict access" toggle)."""

    _key = "restricted_access"
    _attr_icon = "mdi:lock"

    @property
    def is_on(self) -> bool | None:
        prefs = self._station.get("stationPreferences") or {}
        return ((prefs.get("configurations") or {}).get("restrictedAccess") or {}).get("value")

    def _set(self, value: bool) -> Awaitable[None]:
        return self.coordinator.api.set_restricted_access(self._uid, value)


class FloScheduleSwitch(_FloSwitch):
    """On = the station only charges in the schedule's time windows (set in the FLO app)."""

    _key = "charging_schedule"
    _attr_icon = "mdi:calendar-clock"

    @property
    def available(self) -> bool:
        return super().available and isinstance(self._station.get("schedule"), dict)

    @property
    def is_on(self) -> bool | None:
        return (self._station.get("schedule") or {}).get("isEnabled")

    def _set(self, value: bool) -> Awaitable[None]:
        return self.coordinator.api.set_schedule(self._uid, enabled=value)


class FloChargingSwitch(_FloSwitch):
    """On = a session is charging. Turning it on or off starts or stops the session."""

    _key = "charging"
    _attr_icon = "mdi:ev-station"
    _delay = 5  # the station takes a few seconds to start or stop

    @property
    def is_on(self) -> bool:
        # Same rule as the Status sensor: evse.status can stay on "Charging" after the car is done.
        session = self.coordinator.data[self._uid]["session"]
        state = session.get("sessionState") if session else (self._station.get("evse") or {}).get("status")
        return state == "Charging"

    def _set(self, value: bool) -> Awaitable[None]:
        api, uid = self.coordinator.api, self._uid
        if value:
            return api.start_session(uid, self._station["evse"]["id"])
        return api.stop_session(uid)
