"""Restrict access switch for FLO home stations."""
from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError

from .api import FloError
from .const import DOMAIN
from .entity import FloEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(FloRestrictedAccessSwitch(coordinator, uid) for uid in coordinator.data)


class FloRestrictedAccessSwitch(FloEntity, SwitchEntity):
    """On = only the owner can use the station (the app's "Restrict access" toggle)."""

    _attr_name = "Restrict access"
    _attr_icon = "mdi:lock"

    def __init__(self, coordinator, uid: str) -> None:
        super().__init__(coordinator, uid, "restricted_access")

    @property
    def is_on(self) -> bool | None:
        prefs = self.coordinator.data[self._uid]["station"].get("stationPreferences") or {}
        return ((prefs.get("configurations") or {}).get("restrictedAccess") or {}).get("value")

    async def _set(self, value: bool) -> None:
        try:
            await self.coordinator.api.set_restricted_access(self._uid, value)
        except FloError as err:
            raise HomeAssistantError(f"FLO restrict access failed: {err}") from err
        await asyncio.sleep(2)
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
