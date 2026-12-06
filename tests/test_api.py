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


if __name__ == "__main__":
    unittest.main()
