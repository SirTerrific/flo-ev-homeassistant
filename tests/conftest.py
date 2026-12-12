"""Shared fixtures: one FLO station, a mocked FloApi and a config entry."""
import copy
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.flo_ev.const import CONF_REFRESH_TOKEN, DOMAIN

EMAIL = "user@example.com"

STATION = {
    "chargingStationUid": "U1", "model": "FLO Home X3", "vendor": "flo", "firmwareVersion": "3.2.3",
    "connectionStatus": "Online", "associationCode": "PAIR1", "evse": {"id": "E1", "status": "Charging", "connectors": [{"maxAmperage": 40}]},
    "stationPreferences": {"nickname": "Garage", "configurations": {
        "restrictedAccess": {"version": "1.0.0", "value": True}}},
    "schedule": {"isEnabled": False, "seasons": [{"chargingSchedules": [{"days": [0, 1, 2, 3, 4, 5, 6],
        "timePeriods": [{"startTime": 0, "endTime": 360, "powerOutput": 32},
                        {"startTime": 360, "endTime": 1440, "powerOutput": 0}]}]}]},
}
SESSION = {
    "station": {"id": "U1"}, "sessionState": "Charging", "amperage": 39.0, "amperageOffer": 40.0,
    "voltage": 231.0, "energyTransferredWh": 1550, "cost": {"estimatedCost": 0.12}, "durationMs": 600000,
}
SUMMARY = {"energyTransferredWh": 318054, "energyCost": 24.81}
DATA = {"U1": {"station": STATION, "session": SESSION, "summary": SUMMARY, "reward_enrolled": True}}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def data():
    return copy.deepcopy(DATA)


@pytest.fixture
def api_cls(data):
    """The FloApi class as seen by __init__.py; its instance answers fetch_all with a fresh copy
    of `data`, like the real API, so tests can edit `data` between polls."""
    with patch("custom_components.flo_ev.FloApi", autospec=True) as cls:
        cls.return_value.fetch_all.side_effect = lambda: copy.deepcopy(data)
        yield cls


@pytest.fixture
def api(api_cls):
    return api_cls.return_value


@pytest.fixture
def entry(hass):
    e = MockConfigEntry(domain=DOMAIN, title=EMAIL, unique_id=EMAIL, data={CONF_REFRESH_TOKEN: "r0"})
    e.add_to_hass(hass)
    return e


@pytest.fixture
async def loaded(hass, entry, api):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
