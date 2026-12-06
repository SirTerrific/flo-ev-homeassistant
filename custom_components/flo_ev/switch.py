"""Restrict access switch for FLO home stations."""
from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FloError
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(FloRestrictedAccessSwitch(coordinator, uid) for uid in coordinator.data)


def _configurations(data: dict[str, Any]) -> dict[str, Any]:
    return (data["station"].get("stationPreferences") or {}).get("configurations") or {}


class FloRestrictedAccessSwitch(CoordinatorEntity, SwitchEntity):
    """On = only the owner can use the station (the app's "Restrict access" toggle)."""

    _attr_has_entity_name = True
    _attr_name = "Restrict access"
    _attr_icon = "mdi:lock"

    def __init__(self, coordinator, uid: str) -> None:
        super().__init__(coordinator)
        self._uid = uid
        self._attr_unique_id = f"{uid}_restricted_access"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)})

    @property
    def available(self) -> bool:
        return super().available and self._uid in self.coordinator.data

    @property
    def is_on(self) -> bool | None:
        return (_configurations(self.coordinator.data[self._uid]).get("restrictedAccess") or {}).get("value")

    async def _set(self, value: bool) -> None:
        try:
            await self.coordinator.api.set_restricted_access(
                self._uid, _configurations(self.coordinator.data[self._uid]), value
            )
        except FloError as err:
            raise HomeAssistantError(f"FLO restrict access failed: {err}") from err
        await asyncio.sleep(2)
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
