"""Base entity: one FLO station, fed by the shared coordinator."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import FloCoordinator


class FloEntity(CoordinatorEntity[FloCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: FloCoordinator, uid: str, key: str) -> None:
        super().__init__(coordinator)
        self._uid = uid
        self._attr_unique_id = f"{uid}_{key}"
        st = coordinator.data[uid]["station"]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, uid)}, manufacturer=st.get("vendor") or "FLO",
            model=st.get("model"), name=(st.get("stationPreferences") or {}).get("nickname") or st.get("model"),
            sw_version=st.get("firmwareVersion"),
        )

    @property
    def available(self) -> bool:
        return super().available and self._uid in self.coordinator.data
