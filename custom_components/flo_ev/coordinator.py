"""Polls the FLO cloud for every station of the account."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import FloApi, FloAuthError, FloError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__package__)


class FloCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Data is {station_uid: {"station", "session", "summary", "reward_enrolled"}}.

    Buttons and the switch send their commands through `api`, the same client as the poll.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: FloApi) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=SCAN_INTERVAL, config_entry=entry)
        self.api = api

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            return await self.api.fetch_all()
        except FloAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FloError as err:
            raise UpdateFailed(str(err)) from err
