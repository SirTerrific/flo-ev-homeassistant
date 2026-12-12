"""Polls the FLO cloud for every station of the account."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import FloApi, FloAuthError, FloError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__package__)

EVENT_SESSION_STARTED = f"{DOMAIN}_session_started"
EVENT_SESSION_ENDED = f"{DOMAIN}_session_ended"
OFFLINE_ISSUE_AFTER = timedelta(hours=3)


def station_name(station: dict[str, Any]) -> str | None:
    return (station.get("stationPreferences") or {}).get("nickname") or station.get("model")


def max_amps(station: dict[str, Any]) -> int:
    """Highest current the station's connector allows (40 A if FLO does not say)."""
    connectors = (station.get("evse") or {}).get("connectors") or [{}]
    return int(connectors[0].get("maxAmperage") or 40)


def _session_key(session: dict[str, Any] | None) -> Any:
    """None when idle; otherwise the session id, so back-to-back sessions still differ."""
    return None if session is None else session.get("id", "")


class FloCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Data is {station_uid: {"station", "session", "summary", "reward_enrolled"}}.

    Switches and the number send their commands through `api`, the same client as the poll.
    """

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: FloApi) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=SCAN_INTERVAL, config_entry=entry)
        self.api = api
        self._offline_since: dict[str, datetime] = {}

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            new = await self.api.fetch_all()
        except FloAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FloError as err:
            raise UpdateFailed(str(err)) from err
        if self.data is not None:  # no events for sessions already running at startup
            self._fire_session_events(self.data, new)
        self._update_offline_issues(new)
        return new

    def _fire_session_events(self, old: dict[str, dict[str, Any]], new: dict[str, dict[str, Any]]) -> None:
        for uid in old.keys() | new.keys():
            before = (old.get(uid) or {}).get("session")
            after = (new.get(uid) or {}).get("session")
            if _session_key(before) == _session_key(after):
                continue
            if before is not None:
                # Last values seen before the session went away.
                wh = before.get("energyTransferredWh")
                self.hass.bus.async_fire(EVENT_SESSION_ENDED, {
                    "station_uid": uid, "name": station_name(old[uid]["station"]),
                    "energy_kwh": None if wh is None else round(wh / 1000, 3),
                    "cost": (before.get("cost") or {}).get("estimatedCost"),
                })
            if after is not None:
                self.hass.bus.async_fire(EVENT_SESSION_STARTED, {
                    "station_uid": uid, "name": station_name(new[uid]["station"]),
                })

    def _update_offline_issues(self, new: dict[str, dict[str, Any]]) -> None:
        """Raise a repair issue when a station stays offline for OFFLINE_ISSUE_AFTER."""
        now = dt_util.utcnow()
        for uid, d in new.items():
            issue_id = f"station_offline_{uid}"
            if d["station"].get("connectionStatus") in (None, "Online"):
                self._offline_since.pop(uid, None)
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
                continue
            since = self._offline_since.setdefault(uid, now)
            if now - since >= OFFLINE_ISSUE_AFTER:
                ir.async_create_issue(
                    self.hass, DOMAIN, issue_id, is_fixable=False, severity=ir.IssueSeverity.WARNING,
                    translation_key="station_offline",
                    translation_placeholders={
                        "name": str(station_name(d["station"])),
                        "hours": str(int(OFFLINE_ISSUE_AFTER.total_seconds() // 3600)),
                    },
                )
