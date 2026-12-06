"""Start / stop charging buttons for FLO home stations."""
from __future__ import annotations

import asyncio

from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FloError
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        FloButton(coordinator, uid, action) for uid in coordinator.data for action in ("start", "stop")
    )


class FloButton(CoordinatorEntity, ButtonEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, uid: str, action: str) -> None:
        super().__init__(coordinator)
        self._uid = uid
        self._action = action
        self._attr_unique_id = f"{uid}_{action}_charging"
        self._attr_name = "Start charging" if action == "start" else "Stop charging"
        self._attr_icon = "mdi:play" if action == "start" else "mdi:stop"
        # Same identifiers as the sensors: HA attaches the buttons to that device.
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, uid)})

    @property
    def available(self) -> bool:
        return super().available and self._uid in self.coordinator.data

    async def async_press(self) -> None:
        api = self.coordinator.api
        try:
            if self._action == "start":
                evse_id = self.coordinator.data[self._uid]["station"]["evse"]["id"]
                await api.start_session(self._uid, evse_id)
            else:
                await api.stop_session(self._uid)
        except FloError as err:
            raise HomeAssistantError(f"FLO {self._action} failed: {err}") from err
        # The API answers before the station acts; give it a moment, then poll.
        await asyncio.sleep(5)
        await self.coordinator.async_request_refresh()
