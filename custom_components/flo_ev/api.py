"""Async client for the FLO eMobility API (PingOne login, then bearer token)."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
import secrets
from collections.abc import Callable, Iterator
from typing import Any

import aiohttp

from .const import API_URL, AUTH_URL, CLIENT_ID, SCOPE

_LOGGER = logging.getLogger(__name__)


class FloError(Exception):
    """Generic API failure."""


class FloAuthError(FloError):
    """Login or refresh rejected."""


def schedule_periods(sched: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Every time period of a FLO schedule (seasons > chargingSchedules > timePeriods)."""
    for season in sched.get("seasons") or []:
        for day_group in season.get("chargingSchedules") or []:
            yield from day_group.get("timePeriods") or []


class FloApi:
    """Thin client; keeps the refresh token current."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        refresh_token: str | None = None,
        on_new_refresh_token: Callable[[str], None] | None = None,
    ) -> None:
        # login() needs a session with its own cookie jar; refresh and API calls do not.
        self._session = session
        self._lock = asyncio.Lock()
        self.refresh_token = refresh_token
        self._on_new_refresh_token = on_new_refresh_token
        self._access_token: str | None = None

    async def _json(self, method: str, url: str, **kw: Any) -> Any:
        try:
            async with self._session.request(method, url, timeout=aiohttp.ClientTimeout(total=30), **kw) as r:
                body = await r.json(content_type=None)
                return r.status, body
        # ValueError: an HTML error page (502, maintenance) is not JSON.
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise FloError(f"Request to {url} failed: {err}") from err

    async def login(self, username: str, password: str) -> None:
        """Full PKCE flow; sets refresh_token. Password is never kept."""
        try:
            await self._login(username, password)
        # A field missing from a PingOne answer (flow changed, MFA added) is a FLO error, not a crash.
        except (KeyError, TypeError, AttributeError) as err:
            raise FloError(f"unexpected login response: {err!r}") from err

    async def _login(self, username: str, password: str) -> None:
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        st, flow = await self._json("POST", AUTH_URL + "as/authorize", data={
            "client_id": CLIENT_ID, "response_type": "code", "response_mode": "pi.flow",
            "scope": SCOPE, "code_challenge": challenge, "code_challenge_method": "S256",
        })
        if st != 200:
            raise FloError(f"authorize failed: {st}")
        st, chk = await self._json(
            "POST", flow["_links"]["usernamePassword.check"]["href"],
            json={"username": username, "password": password},
            headers={"Content-Type": "application/vnd.pingidentity.usernamePassword.check+json"},
        )
        if st == 400:
            raise FloAuthError("invalid credentials")
        if st != 200 or chk.get("status") != "COMPLETED":
            raise FloError(f"login failed: {st} {chk.get('status') if isinstance(chk, dict) else chk}")
        st, res = await self._json("GET", chk["resumeUrl"])
        if st != 200 or "authorizeResponse" not in res:
            raise FloError(f"resume failed: {st}")
        st, tok = await self._json("POST", AUTH_URL + "as/token", data={
            "client_id": CLIENT_ID, "grant_type": "authorization_code",
            "code": res["authorizeResponse"]["code"], "code_verifier": verifier,
        })
        if st != 200:
            raise FloError(f"token failed: {st}")
        self._store(tok)

    async def refresh(self) -> None:
        if not self.refresh_token:
            raise FloAuthError("no refresh token")
        st, tok = await self._json("POST", AUTH_URL + "as/token", data={
            "client_id": CLIENT_ID, "grant_type": "refresh_token", "refresh_token": self.refresh_token,
        })
        if st in (400, 401):
            raise FloAuthError("refresh token rejected")
        if st != 200:
            raise FloError(f"refresh failed: {st}")
        try:
            self._store(tok)
        except (KeyError, TypeError) as err:
            raise FloError(f"unexpected refresh response: {err!r}") from err

    def _store(self, tok: dict) -> None:
        self._access_token = tok["access_token"]
        # Field names and lifetime only, never the tokens themselves.
        _LOGGER.debug("token response: expires_in=%s fields=%s", tok.get("expires_in"), sorted(tok))
        new = tok.get("refresh_token")
        if not new or new == self.refresh_token:
            return
        self.refresh_token = new
        # Save at once: a restart before the next successful poll must not lose it.
        if self._on_new_refresh_token:
            self._on_new_refresh_token(new)

    async def _renew(self, stale: str | None) -> None:
        # One refresh at a time: polls and button presses share this client, and a
        # second refresh with an already-rotated refresh token would be rejected.
        async with self._lock:
            if self._access_token == stale:  # nobody renewed it while we waited
                await self.refresh()

    async def call(self, method: str, path: str, **kw: Any) -> Any:
        """API call with one automatic token refresh on 401."""
        for attempt in (0, 1):
            if self._access_token is None:
                await self._renew(None)
            token = self._access_token
            st, body = await self._json(
                method, API_URL + path, headers={"Authorization": f"Bearer {token}"}, **kw
            )
            if st == 401 and attempt == 0:
                await self._renew(token)
                continue
            if st == 401:
                raise FloAuthError("unauthorized")
            if not 200 <= st < 300:
                raise FloError(f"{method} {path} -> {st}")
            return body

    async def start_session(self, uid: str, evse_id: str) -> None:
        # Same body as the app: connectorId is always null there.
        await self.call("POST", f"v3.1/homestation/chargingstation/{uid}/session/start",
                        json={"evseId": evse_id, "connectorId": None})

    async def stop_session(self, uid: str) -> None:
        await self.call("POST", f"v3.1/homestation/chargingstation/{uid}/session/stop")

    async def set_restricted_access(self, uid: str, value: bool) -> None:
        """Toggle "Restrict access". Like the app, send the whole current configuration back.

        Read it fresh first: the poll can be 60 s old, and sending that copy back would
        undo any setting changed in the app since then.
        """
        st = await self._station(uid)
        configurations = (st.get("stationPreferences") or {}).get("configurations") or {}
        old = configurations.get("restrictedAccess") or {}
        body = {**configurations, "restrictedAccess": {"version": old.get("version", "1.0.0"), "value": value}}
        await self.call("PUT", f"v3.1/homestation/{uid}/configuration", json=body)

    async def set_schedule(self, uid: str, *, enabled: bool | None = None, amps: int | None = None) -> None:
        """Turn the charging schedule on/off, or set the current of its charging periods.

        Like Restrict access, the schedule is read fresh and sent back whole. Paused
        periods (powerOutput 0) keep their value, so the time windows do not change.
        """
        sched = (await self._station(uid)).get("schedule")
        if not isinstance(sched, dict):
            raise FloError(f"station {uid} has no schedule")
        if enabled is not None:
            sched["isEnabled"] = enabled
        if amps is not None:
            for period in schedule_periods(sched):
                if (period.get("powerOutput") or 0) > 0:
                    period["powerOutput"] = amps
        await self.call("PUT", f"v3.1/homestation/{uid}/schedule", json=sched)

    async def session_history(self, uid: str, max_pages: int = 200) -> list[dict[str, Any]]:
        """All past sessions of a station, following nextLink page by page."""
        path: str | None = f"v3.1/homestation/chargingstation/{uid}/session/history"
        sessions: list[dict[str, Any]] = []
        seen: set[str] = set()
        while path and path not in seen and len(seen) < max_pages:
            seen.add(path)
            page = await self.call("GET", path) or {}
            sessions.extend(page.get("sessions") or [])
            nxt = page.get("nextLink")
            path = nxt.removeprefix(API_URL).lstrip("/") if isinstance(nxt, str) else None
        return sessions

    async def _station(self, uid: str) -> dict[str, Any]:
        stations = (await self.call("GET", "v3.1/homestation")).get("ocpiHomeStations") or []
        st = next((s for s in stations if s.get("chargingStationUid") == uid), None)
        if st is None:
            raise FloError(f"station {uid} not found")
        return st

    async def _optional(self, path: str) -> dict[str, Any]:
        """GET extra data; {} on failure so live data keeps flowing. Auth errors still raise (reauth)."""
        try:
            return await self.call("GET", path) or {}
        except FloAuthError:
            raise
        except FloError:
            return {}

    async def fetch_all(self) -> dict[str, dict[str, Any]]:
        """Return {station_uid: {"station", "session", "summary"}}."""
        stations = await self.call("GET", "v3.1/homestation")
        sessions = await self.call("GET", "v3.1/user/sessions")
        enrolled = (await self._optional("v3.0/user/profile")).get("isSubscribedToRewardProgram")
        out: dict[str, dict[str, Any]] = {}
        for st in (stations.get("ocpiHomeStations") or []):
            uid = st["chargingStationUid"]
            summary = (await self._optional(f"v3.1/homestation/chargingstation/{uid}/session/summary")).get("last31Days")
            session = next((s for s in sessions if s.get("station", {}).get("id") == uid), None)
            out[uid] = {"station": st, "session": session, "summary": summary,
                       "reward_enrolled": enrolled}
        return out
