"""FLO EV Charging integration."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval

from .api import FloApi, FloError
from .const import CONF_REFRESH_TOKEN
from .coordinator import FloCoordinator, station_name

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor", "switch", "number"]
HISTORY_INTERVAL = timedelta(hours=6)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    def _save_token(token: str) -> None:
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_REFRESH_TOKEN: token})

    api = FloApi(async_get_clientsession(hass), entry.data[CONF_REFRESH_TOKEN], _save_token)
    coordinator = FloCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    _remove_old_buttons(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if "recorder" in hass.config.components:
        async def _import(_now: Any = None) -> None:
            await _async_import_history(hass, coordinator)

        entry.async_create_background_task(hass, _import(), "flo_ev history import")
        entry.async_on_unload(async_track_time_interval(hass, _import, HISTORY_INTERVAL))
    return True


def _remove_old_buttons(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The Charging switch replaced the Start / Stop buttons; drop their old entities."""
    reg = er.async_get(hass)
    for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
        if ent.domain == "button":
            reg.async_remove(ent.entity_id)


async def _async_import_history(hass: HomeAssistant, coordinator: FloCoordinator) -> None:
    """Import the history of every station; a failure is logged, never raised."""
    from .history import async_import_history  # needs the recorder, loaded only when it runs

    for uid, d in (coordinator.data or {}).items():
        st = d["station"]
        name = station_name(st) or uid
        connectors = (st.get("evse") or {}).get("connectors") or [{}]
        power_kw = (connectors[0].get("maxAmperage") or 40) * 0.24  # amps x 240 V
        try:
            await async_import_history(hass, coordinator.api, uid, name, power_kw)
        except FloError as err:
            _LOGGER.warning("FLO history import failed for %s: %s", name, err)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
