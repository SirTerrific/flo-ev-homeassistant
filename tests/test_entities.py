"""Sensors, switches and the current limit."""
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.flo_ev.api import FloError
from custom_components.flo_ev.const import DOMAIN


def _state(hass, entity_id):
    return hass.states.get(entity_id).state


async def test_sensor_values_while_charging(hass, loaded):
    expected = {
        "status": "Charging", "connection": "Online", "power": "9009", "current": "39.0",
        "current_offered": "40.0", "voltage": "231.0", "reward_program": "enrolled",
        "session_energy": "1.55", "session_cost": "0.12", "session_duration": "10",
        "energy_last_31_days": "318.054", "cost_last_31_days": "24.81",
    }
    assert {k: _state(hass, f"sensor.garage_{k}") for k in expected} == expected
    # Raw EVSE status is disabled by default.
    assert hass.states.get("sensor.garage_evse_status_raw") is None


async def test_device_info(hass, loaded):
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, "U1"), loaded.entry_id)
    assert (device.name, device.model, device.manufacturer, device.sw_version) == (
        "Garage", "FLO Home X3", "flo", "3.2.3")


@pytest.fixture
def idle(data):
    """No session; reward status unknown; no 31-day summary."""
    data["U1"].update(session=None, summary=None, reward_enrolled=None)
    data["U1"]["station"]["evse"]["status"] = "Available"


async def test_sensors_without_session(hass, idle, loaded):
    assert _state(hass, "sensor.garage_status") == "Available"  # falls back to the EVSE status
    for key in ("power", "current", "session_energy", "session_duration", "reward_program", "energy_last_31_days"):
        assert _state(hass, f"sensor.garage_{key}") == STATE_UNKNOWN


async def test_reward_not_enrolled(hass, data, loaded):
    data["U1"]["reward_enrolled"] = False
    await loaded.runtime_data.async_refresh()
    assert _state(hass, "sensor.garage_reward_program") == "not enrolled"


async def test_missing_field_gives_unknown(hass, data, loaded):
    data["U1"]["session"] = None
    del data["U1"]["station"]["evse"]
    await loaded.runtime_data.async_refresh()
    assert _state(hass, "sensor.garage_status") == STATE_UNKNOWN


async def test_station_removed_makes_entities_unavailable(hass, data, loaded):
    data.clear()
    await loaded.runtime_data.async_refresh()
    for entity_id in ("sensor.garage_status", "switch.garage_restrict_access", "switch.garage_charging"):
        assert _state(hass, entity_id) == STATE_UNAVAILABLE


@pytest.fixture
def no_wait():
    """Skip the settle delay after a command. Patches asyncio.sleep for the whole test."""
    with patch("asyncio.sleep", AsyncMock()):
        yield


async def _call(hass, domain, service, entity_id):
    await hass.services.async_call(domain, service, {"entity_id": entity_id}, blocking=True)


async def test_old_buttons_are_removed(hass, entry, api):
    reg = er.async_get(hass)
    reg.async_get_or_create("button", DOMAIN, "U1_start_charging", config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert reg.async_get_entity_id("button", DOMAIN, "U1_start_charging") is None


async def test_restrict_access_switch(hass, api, loaded, no_wait):
    assert _state(hass, "switch.garage_restrict_access") == "on"
    await _call(hass, "switch", "turn_off", "switch.garage_restrict_access")
    api.set_restricted_access.assert_awaited_with("U1", False)
    await _call(hass, "switch", "turn_on", "switch.garage_restrict_access")
    api.set_restricted_access.assert_awaited_with("U1", True)


async def test_restrict_access_error(hass, api, loaded, no_wait):
    api.set_restricted_access.side_effect = FloError("500")
    with pytest.raises(HomeAssistantError, match="restricted_access failed"):
        await _call(hass, "switch", "turn_on", "switch.garage_restrict_access")


async def test_schedule_switch(hass, api, data, loaded, no_wait):
    assert _state(hass, "switch.garage_charging_schedule") == "off"
    await _call(hass, "switch", "turn_on", "switch.garage_charging_schedule")
    api.set_schedule.assert_awaited_with("U1", enabled=True)
    await _call(hass, "switch", "turn_off", "switch.garage_charging_schedule")
    api.set_schedule.assert_awaited_with("U1", enabled=False)


async def test_charging_switch(hass, api, data, loaded, no_wait):
    assert _state(hass, "switch.garage_charging") == "on"
    await _call(hass, "switch", "turn_off", "switch.garage_charging")
    api.stop_session.assert_awaited_once_with("U1")
    await _call(hass, "switch", "turn_on", "switch.garage_charging")
    api.start_session.assert_awaited_once_with("U1", "E1")


async def test_charging_switch_off_when_idle(hass, idle, loaded):
    assert _state(hass, "switch.garage_charging") == "off"


async def test_charging_switch_ignores_stale_evse_status(hass, data, loaded):
    # The car is done but the raw EVSE status is still "Charging": the session wins.
    data["U1"]["session"]["sessionState"] = "NotCharging"
    await loaded.runtime_data.async_refresh()
    assert _state(hass, "switch.garage_charging") == "off"


async def test_current_limit(hass, api, loaded, no_wait):
    st = hass.states.get("number.garage_current_limit")
    assert (st.state, st.attributes["min"], st.attributes["max"]) == ("32", 6, 40)
    await hass.services.async_call("number", "set_value", {"entity_id": "number.garage_current_limit",
                                                           "value": 16}, blocking=True)
    api.set_schedule.assert_awaited_once_with("U1", amps=16)


async def test_current_limit_error(hass, api, loaded, no_wait):
    api.set_schedule.side_effect = FloError("500")
    with pytest.raises(HomeAssistantError, match="current limit failed"):
        await hass.services.async_call("number", "set_value", {"entity_id": "number.garage_current_limit",
                                                               "value": 16}, blocking=True)


async def test_no_schedule(hass, data, loaded):
    del data["U1"]["station"]["schedule"]
    await loaded.runtime_data.async_refresh()
    assert _state(hass, "number.garage_current_limit") == STATE_UNAVAILABLE
    assert _state(hass, "switch.garage_charging_schedule") == STATE_UNAVAILABLE
