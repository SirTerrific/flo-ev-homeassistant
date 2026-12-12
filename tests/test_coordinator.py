"""Session events, the offline repair issue and diagnostics."""
from datetime import timedelta

from homeassistant.helpers import entity_registry as er, issue_registry as ir
from pytest_homeassistant_custom_component.common import async_capture_events

from custom_components.flo_ev.const import DOMAIN
from custom_components.flo_ev.diagnostics import async_get_config_entry_diagnostics


async def test_session_events(hass, data, loaded):
    started = async_capture_events(hass, "flo_ev_session_started")
    ended = async_capture_events(hass, "flo_ev_session_ended")
    coordinator = loaded.runtime_data

    await coordinator.async_refresh()  # same session: nothing
    assert not started and not ended

    session = data["U1"].pop("session")
    data["U1"]["session"] = None
    await coordinator.async_refresh()
    assert [e.data for e in ended] == [
        {"station_uid": "U1", "name": "Garage", "energy_kwh": 1.55, "cost": 0.12}]

    data["U1"]["session"] = session
    await coordinator.async_refresh()
    assert [e.data for e in started] == [{"station_uid": "U1", "name": "Garage"}]


async def test_no_event_for_session_running_at_startup(hass, entry, api):
    # The fixture data already has a session; loading must not report it as new.
    started = async_capture_events(hass, "flo_ev_session_started")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not started


async def test_offline_issue(hass, data, loaded, freezer):
    coordinator = loaded.runtime_data
    issues = ir.async_get(hass)
    data["U1"]["station"]["connectionStatus"] = "Offline"

    await coordinator.async_refresh()
    freezer.tick(timedelta(hours=2))
    await coordinator.async_refresh()
    assert issues.async_get_issue(DOMAIN, "station_offline_U1") is None

    freezer.tick(timedelta(hours=1))
    await coordinator.async_refresh()
    issue = issues.async_get_issue(DOMAIN, "station_offline_U1")
    assert issue.translation_placeholders == {"name": "Garage", "hours": "3"}

    data["U1"]["station"]["connectionStatus"] = "Online"
    await coordinator.async_refresh()
    assert issues.async_get_issue(DOMAIN, "station_offline_U1") is None


async def test_diagnostics_hide_secrets(hass, loaded):
    diag = await async_get_config_entry_diagnostics(hass, loaded)
    text = str(diag)
    for secret in ("r0", "user@example.com", "Garage", "U1", "PAIR1"):
        assert f"'{secret}'" not in text
    assert diag["stations"][0]["station"]["model"] == "FLO Home X3"


async def test_french_names(hass, entry, api):
    hass.config.language = "fr"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, "U1_status")
    assert hass.states.get(entity_id).attributes["friendly_name"] == "Garage Statut"
