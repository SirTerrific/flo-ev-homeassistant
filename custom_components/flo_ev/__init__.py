"""FLO EV Charging integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import FloApi, FloAuthError, FloError
from .const import CONF_REFRESH_TOKEN, DOMAIN, SCAN_INTERVAL

PLATFORMS = ["sensor", "button", "switch"]
_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    def _save_token(token: str) -> None:
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_REFRESH_TOKEN: token})

    api = FloApi(async_get_clientsession(hass),entry.data[CONF_REFRESH_TOKEN], _save_token)

    async def _update():
        try:
            return await api.fetch_all()
        except FloAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FloError as err:
            raise UpdateFailed(str(err)) from err

    coordinator = DataUpdateCoordinator(
        hass, _LOGGER, name=DOMAIN, update_method=_update, update_interval=SCAN_INTERVAL,
        config_entry=entry,
    )
    coordinator.api = api  # buttons send start/stop through the same client
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)
    return ok
