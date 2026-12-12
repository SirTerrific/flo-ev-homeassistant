"""Setup, unload, token saving and error handling of the config entry."""
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState

from custom_components.flo_ev.api import FloAuthError, FloError
from custom_components.flo_ev.const import CONF_REFRESH_TOKEN


async def test_setup_and_unload(hass, loaded):
    assert loaded.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.garage_status").state == "Charging"
    assert await hass.config_entries.async_unload(loaded.entry_id)
    assert loaded.state is ConfigEntryState.NOT_LOADED


async def test_rotated_refresh_token_is_saved(hass, loaded, api_cls):
    save = api_cls.call_args.args[2]
    save("r1")
    assert loaded.data[CONF_REFRESH_TOKEN] == "r1"


async def test_auth_error_starts_reauth(hass, entry, api):
    api.fetch_all.side_effect = FloAuthError("refresh token rejected")
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]


async def test_flo_error_retries_setup(hass, entry, api):
    api.fetch_all.side_effect = FloError("502")
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
