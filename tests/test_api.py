"""FloApi: PingOne login, token refresh, API calls. No Home Assistant instance needed."""
import asyncio
import copy
import base64
import hashlib

import aiohttp
import pytest

from custom_components.flo_ev import api as api_mod
from custom_components.flo_ev.const import API_URL, AUTH_URL


class _Resp:
    def __init__(self, status, body):
        self.status, self._body = status, body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def json(self, content_type=None):
        await asyncio.sleep(0)  # yield like real I/O, so concurrent calls interleave
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


class FakeSession:
    """401 for any bearer token except the current one; each refresh rotates both tokens."""

    def __init__(self):
        self.refreshes = 0
        self.valid = "access-0"

    def request(self, method, url, **kw):
        if url.endswith("as/token"):
            assert kw["data"]["refresh_token"] == f"refresh-{self.refreshes}", "stale refresh token used"
            self.refreshes += 1
            self.valid = f"access-{self.refreshes}"
            return _Resp(200, {"access_token": self.valid, "refresh_token": f"refresh-{self.refreshes}"})
        if kw["headers"]["Authorization"] != f"Bearer {self.valid}":
            return _Resp(401, None)
        return _Resp(200, {"ok": True})


class RouteSession:
    """Answers by URL ({url or API path: (status, body)}); records every request."""

    def __init__(self, routes):
        self.routes, self.sent = routes, []

    def request(self, method, url, **kw):
        path = url.removeprefix(API_URL)
        self.sent.append((method, path, kw))
        answer = self.routes[path]
        if isinstance(answer, Exception):
            raise answer
        return _Resp(*answer)


def _api(routes, refresh_token="r"):
    api = api_mod.FloApi(RouteSession(routes), refresh_token)
    api._access_token = "t"
    return api


STATION = {"chargingStationUid": "U1", "evse": {"id": "E1"}, "stationPreferences": {"configurations": {
    "restrictedAccess": {"version": "1.0.0", "value": False}, "other": {"value": 7}}}}


# --- token handling -------------------------------------------------------------------------

async def test_401_refreshes_once_and_saves_rotated_token():
    session, saved = FakeSession(), []
    api = api_mod.FloApi(session, "refresh-0", saved.append)
    api._access_token = "expired"
    # A poll and a button press hit the expired token at the same time.
    results = await asyncio.gather(api.call("GET", "a"), api.call("GET", "b"))
    assert results == [{"ok": True}, {"ok": True}]
    assert session.refreshes == 1
    assert saved == ["refresh-1"]
    assert api.refresh_token == "refresh-1"


async def test_first_call_gets_a_token():
    session = FakeSession()
    api = api_mod.FloApi(session, "refresh-0")
    assert await api.call("GET", "a") == {"ok": True}
    assert session.refreshes == 1


async def test_refresh_without_token_is_auth_error():
    with pytest.raises(api_mod.FloAuthError):
        await api_mod.FloApi(RouteSession({})).refresh()


@pytest.mark.parametrize(("answer", "error"), [
    ((400, {"error": "invalid_grant"}), api_mod.FloAuthError),
    ((401, None), api_mod.FloAuthError),
    ((500, None), api_mod.FloError),
    ((200, {"no_access_token": 1}), api_mod.FloError),
])
async def test_refresh_errors(answer, error):
    api = _api({AUTH_URL + "as/token": answer})
    with pytest.raises(error):
        await api.refresh()


async def test_unchanged_refresh_token_is_not_saved():
    saved = []
    api = api_mod.FloApi(RouteSession({AUTH_URL + "as/token": (200, {"access_token": "a"})}), "r", saved.append)
    await api.refresh()
    assert (api.refresh_token, saved) == ("r", [])


# --- API calls ------------------------------------------------------------------------------

async def test_401_after_refresh_is_auth_error():
    api = _api({"x": (401, None), AUTH_URL + "as/token": (200, {"access_token": "t2"})})
    with pytest.raises(api_mod.FloAuthError):
        await api.call("GET", "x")


async def test_server_error_is_flo_error():
    with pytest.raises(api_mod.FloError, match="GET x -> 503"):
        await _api({"x": (503, None)}).call("GET", "x")


@pytest.mark.parametrize("failure", [aiohttp.ClientError("down"), TimeoutError()])
async def test_network_failure_is_flo_error(failure):
    with pytest.raises(api_mod.FloError):
        await _api({"x": failure}).call("GET", "x")


async def test_html_error_page_is_flo_error():
    with pytest.raises(api_mod.FloError):
        await _api({"x": (502, ValueError("not JSON"))}).call("GET", "x")


async def test_start_and_stop_session():
    api = _api({"v3.1/homestation/chargingstation/U1/session/start": (200, None),
                "v3.1/homestation/chargingstation/U1/session/stop": (200, None)})
    await api.start_session("U1", "E1")
    await api.stop_session("U1")
    (m1, p1, kw1), (m2, p2, _) = api._session.sent
    assert (m1, p1, kw1["json"]) == ("POST", "v3.1/homestation/chargingstation/U1/session/start",
                                     {"evseId": "E1", "connectorId": None})
    assert (m2, p2) == ("POST", "v3.1/homestation/chargingstation/U1/session/stop")


# --- fetch_all ------------------------------------------------------------------------------

FETCH_ROUTES = {
    "v3.1/homestation": (200, {"ocpiHomeStations": [STATION]}),
    "v3.1/user/sessions": (200, [{"station": {"id": "OTHER"}}, {"station": {"id": "U1"}, "sessionState": "Charging"}]),
    "v3.0/user/profile": (200, {"isSubscribedToRewardProgram": True}),
    "v3.1/homestation/chargingstation/U1/session/summary": (500, None),
}


async def test_optional_failure_keeps_live_data():
    out = await _api(FETCH_ROUTES).fetch_all()
    assert out["U1"]["session"]["sessionState"] == "Charging"
    assert out["U1"]["summary"] is None
    assert out["U1"]["reward_enrolled"] is True


async def test_summary_is_last_31_days():
    routes = {**FETCH_ROUTES, "v3.1/homestation/chargingstation/U1/session/summary":
              (200, {"last31Days": {"energyCost": 1.5}})}
    assert (await _api(routes).fetch_all())["U1"]["summary"] == {"energyCost": 1.5}


async def test_auth_error_on_optional_call_still_raises():
    # 401 even after refresh: must reach HA as an auth failure, so it starts reauth.
    api = _api({**FETCH_ROUTES, "v3.0/user/profile": (401, None)})
    api.refresh = lambda: asyncio.sleep(0)
    with pytest.raises(api_mod.FloAuthError):
        await api.fetch_all()


# --- Restrict access ------------------------------------------------------------------------

async def test_restricted_access_sends_fresh_configuration():
    # The app changed "other" to 9 after the last poll; that change must survive.
    fresh = {**STATION, "stationPreferences": {"configurations": {
        "restrictedAccess": {"version": "1.0.0", "value": False}, "other": {"value": 9}}}}
    api = _api({"v3.1/homestation": (200, {"ocpiHomeStations": [fresh]}),
                "v3.1/homestation/U1/configuration": (200, None)})
    await api.set_restricted_access("U1", True)
    method, path, kw = api._session.sent[-1]
    assert (method, path) == ("PUT", "v3.1/homestation/U1/configuration")
    assert kw["json"] == {"restrictedAccess": {"version": "1.0.0", "value": True}, "other": {"value": 9}}


async def test_restricted_access_unknown_station():
    api = _api({"v3.1/homestation": (200, {"ocpiHomeStations": []})})
    with pytest.raises(api_mod.FloError, match="not found"):
        await api.set_restricted_access("U1", True)


# --- schedule and history -------------------------------------------------------------------

SCHEDULE = {"kind": "manual", "isEnabled": False, "seasons": [{"chargingSchedules": [{"timePeriods": [
    {"startTime": 0, "endTime": 360, "powerOutput": 40}, {"startTime": 360, "endTime": 1440, "powerOutput": 0}]}]}]}


@pytest.mark.parametrize(("kw", "enabled", "outputs"), [
    ({"enabled": True}, True, [40, 0]),
    ({"amps": 16}, False, [16, 0]),  # paused period stays at 0
])
async def test_set_schedule_sends_fresh_schedule(kw, enabled, outputs):
    api = _api({"v3.1/homestation": (200, {"ocpiHomeStations": [{**STATION, "schedule": copy.deepcopy(SCHEDULE)}]}),
                "v3.1/homestation/U1/schedule": (200, None)})
    await api.set_schedule("U1", **kw)
    method, path, sent = api._session.sent[-1]
    assert (method, path) == ("PUT", "v3.1/homestation/U1/schedule")
    assert sent["json"]["isEnabled"] is enabled and sent["json"]["kind"] == "manual"
    assert [p["powerOutput"] for p in api_mod.schedule_periods(sent["json"])] == outputs


async def test_set_schedule_without_schedule():
    api = _api({"v3.1/homestation": (200, {"ocpiHomeStations": [STATION]})})
    with pytest.raises(api_mod.FloError, match="no schedule"):
        await api.set_schedule("U1", enabled=True)


async def test_session_history_follows_pages():
    base = "v3.1/homestation/chargingstation/U1/session/history"
    api = _api({base: (200, {"sessions": [{"id": 1}], "nextLink": API_URL + base + "?page=2"}),
                base + "?page=2": (200, {"sessions": [{"id": 2}], "nextLink": "/" + base + "?page=2"})})
    assert await api.session_history("U1") == [{"id": 1}, {"id": 2}]  # a repeated link stops


# --- PingOne login --------------------------------------------------------------------------

CHECK, RESUME = "https://auth.example/check", "https://auth.example/resume"
LOGIN_ROUTES = {
    AUTH_URL + "as/authorize": (200, {"_links": {"usernamePassword.check": {"href": CHECK}}}),
    CHECK: (200, {"status": "COMPLETED", "resumeUrl": RESUME}),
    RESUME: (200, {"authorizeResponse": {"code": "c"}}),
    AUTH_URL + "as/token": (200, {"access_token": "a", "refresh_token": "r1", "expires_in": 3600}),
}


async def test_login_runs_pkce_flow():
    session = RouteSession(LOGIN_ROUTES)
    api = api_mod.FloApi(session)
    await api.login("user@example.com", "pw")
    assert api.refresh_token == "r1"
    sent = {url: kw for _, url, kw in session.sent}
    assert sent[CHECK]["json"] == {"username": "user@example.com", "password": "pw"}
    # The verifier sent with the code must match the challenge sent at the start.
    challenge = sent[AUTH_URL + "as/authorize"]["data"]["code_challenge"]
    verifier = sent[AUTH_URL + "as/token"]["data"]["code_verifier"]
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert challenge == expected
    assert sent[AUTH_URL + "as/token"]["data"]["code"] == "c"


@pytest.mark.parametrize(("url", "answer", "error"), [
    (AUTH_URL + "as/authorize", (500, None), api_mod.FloError),
    (CHECK, (400, {"code": "INVALID_CREDENTIALS"}), api_mod.FloAuthError),
    (CHECK, (200, {"status": "OTP_REQUIRED"}), api_mod.FloError),
    (RESUME, (500, {}), api_mod.FloError),
    (AUTH_URL + "as/token", (500, None), api_mod.FloError),
])
async def test_login_errors(url, answer, error):
    api = api_mod.FloApi(RouteSession({**LOGIN_ROUTES, url: answer}))
    with pytest.raises(error):
        await api.login("a", "b")


async def test_unexpected_pingone_answer_is_flo_error():
    # Authorize answers 200 but without the password step (e.g. MFA flow).
    api = api_mod.FloApi(RouteSession({**LOGIN_ROUTES, AUTH_URL + "as/authorize": (200, {"_links": {}})}))
    with pytest.raises(api_mod.FloError, match="unexpected login response"):
        await api.login("a", "b")

