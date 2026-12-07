"""FloApi token handling. Run: python -m unittest discover tests (needs aiohttp, not HA)."""
import asyncio
import importlib
import sys
import types
import unittest
from pathlib import Path

# Load flo_ev.api without running flo_ev/__init__.py (that one needs Home Assistant).
_pkg = types.ModuleType("flo_ev")
_pkg.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "flo_ev")]
sys.modules["flo_ev"] = _pkg
api_mod = importlib.import_module("flo_ev.api")


class _Resp:
    def __init__(self, status, body):
        self.status, self._body = status, body

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def json(self, content_type=None):
        await asyncio.sleep(0)  # yield like real I/O, so concurrent calls interleave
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


class TokenTest(unittest.IsolatedAsyncioTestCase):
    async def test_401_refreshes_once_and_saves_rotated_token(self):
        session, saved = FakeSession(), []
        api = api_mod.FloApi(session, "refresh-0", saved.append)
        api._access_token = "expired"
        # A poll and a button press hit the expired token at the same time.
        results = await asyncio.gather(api.call("GET", "a"), api.call("GET", "b"))
        self.assertEqual(results, [{"ok": True}, {"ok": True}])
        self.assertEqual(session.refreshes, 1)
        self.assertEqual(saved, ["refresh-1"])
        self.assertEqual(api.refresh_token, "refresh-1")


class RouteSession:
    """Answers by URL path: {path: (status, body)}; records every request."""

    def __init__(self, routes):
        self.routes, self.sent = routes, []

    def request(self, method, url, **kw):
        path = url.removeprefix(api_mod.API_URL)
        self.sent.append((method, path, kw.get("json")))
        return _Resp(*self.routes[path])


STATION = {"chargingStationUid": "U1", "evse": {"id": "E1"}, "stationPreferences": {"configurations": {
    "restrictedAccess": {"version": "1.0.0", "value": False}, "other": {"value": 7}}}}


def _api(routes):
    api = api_mod.FloApi(RouteSession(routes), "r")
    api._access_token = "t"
    return api


class FetchAllTest(unittest.IsolatedAsyncioTestCase):
    routes = {
        "v3.1/homestation": (200, {"ocpiHomeStations": [STATION]}),
        "v3.1/user/sessions": (200, [{"station": {"id": "U1"}, "sessionState": "Charging"}]),
        "v3.0/user/profile": (200, {"isSubscribedToRewardProgram": True}),
        "v3.1/homestation/chargingstation/U1/session/summary": (500, None),
    }

    async def test_optional_failure_keeps_live_data(self):
        out = await _api(self.routes).fetch_all()
        self.assertEqual(out["U1"]["session"]["sessionState"], "Charging")
        self.assertIsNone(out["U1"]["summary"])
        self.assertTrue(out["U1"]["reward_enrolled"])

    async def test_auth_error_on_optional_call_still_raises(self):
        # 401 even after refresh: must reach HA as an auth failure, so it starts reauth.
        api = _api({**self.routes, "v3.0/user/profile": (401, None)})
        api.refresh = lambda: asyncio.sleep(0)
        with self.assertRaises(api_mod.FloAuthError):
            await api.fetch_all()


class RestrictedAccessTest(unittest.IsolatedAsyncioTestCase):
    async def test_sends_fresh_configuration(self):
        # The app changed "other" to 9 after the last poll; that change must survive.
        fresh = {**STATION, "stationPreferences": {"configurations": {
            "restrictedAccess": {"version": "1.0.0", "value": False}, "other": {"value": 9}}}}
        api = _api({"v3.1/homestation": (200, {"ocpiHomeStations": [fresh]}),
                    "v3.1/homestation/U1/configuration": (200, None)})
        await api.set_restricted_access("U1", True)
        method, path, body = api._session.sent[-1]
        self.assertEqual((method, path), ("PUT", "v3.1/homestation/U1/configuration"))
        self.assertEqual(body, {"restrictedAccess": {"version": "1.0.0", "value": True}, "other": {"value": 9}})


class LoginTest(unittest.IsolatedAsyncioTestCase):
    async def test_unexpected_pingone_answer_is_flo_error(self):
        # Authorize answers 200 but without the password step (e.g. MFA flow).
        class S:
            def request(self, method, url, **kw):
                return _Resp(200, {"status": "OTP_REQUIRED", "_links": {}})
        with self.assertRaises(api_mod.FloError):
            await api_mod.FloApi(S()).login("a", "b")


if __name__ == "__main__":
    unittest.main()
