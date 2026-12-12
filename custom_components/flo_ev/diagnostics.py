"""Diagnostics download: entry and latest FLO data, without tokens or personal details."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_REFRESH_TOKEN

TO_REDACT = {
    CONF_REFRESH_TOKEN, "title", "unique_id", "email", "id", "uid", "chargingStationUid",
    "serialNumber", "nickname", "name", "address", "latitude", "longitude", "userId",
    # Seen in real station data: pairing code, ids, serial and Wi-Fi name.
    "associationCode", "chargingStationId", "physicalReference", "networkId", "ssid",
}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        # A list, not the uid-keyed dict: the keys themselves are station ids.
        "stations": [async_redact_data(d, TO_REDACT) for d in entry.runtime_data.data.values()],
    }
