"""Config flow and reauth flow."""
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.flo_ev.api import FloAuthError, FloError
from custom_components.flo_ev.const import CONF_REFRESH_TOKEN, DOMAIN

from .conftest import EMAIL


@pytest.fixture
def flow_api():
    """FloApi as seen by the config flow; login succeeds and yields refresh token "new"."""
    with patch("custom_components.flo_ev.config_flow.FloApi", autospec=True) as cls, \
            patch("custom_components.flo_ev.async_setup_entry", return_value=True):
        cls.return_value.refresh_token = "new"
        yield cls.return_value


async def _start(hass):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})


async def test_user_creates_entry(hass, flow_api):
    result = await _start(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"email": "User@Example.com", "password": "pw"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "User@Example.com"
    assert result["data"] == {CONF_REFRESH_TOKEN: "new"}
    assert result["result"].unique_id == EMAIL
    flow_api.login.assert_awaited_once_with("User@Example.com", "pw")


@pytest.mark.parametrize(("error", "reason"), [(FloAuthError("x"), "invalid_auth"), (FloError("x"), "cannot_connect")])
async def test_user_errors(hass, flow_api, error, reason):
    flow_api.login.side_effect = error
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL, "password": "pw"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": reason}


async def test_user_already_configured(hass, flow_api, entry):
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"email": EMAIL, "password": "pw"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    flow_api.login.assert_not_awaited()


async def test_reauth_uses_unique_id_not_title(hass, flow_api, entry):
    # The user renamed the entry; the login must still use the account e-mail.
    hass.config_entries.async_update_entry(entry, title="Borne garage")
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"password": "pw"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    flow_api.login.assert_awaited_once_with(EMAIL, "pw")
    assert entry.data[CONF_REFRESH_TOKEN] == "new"


async def test_reauth_wrong_password(hass, flow_api, entry):
    flow_api.login.side_effect = FloAuthError("x")
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"password": "bad"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    assert entry.data[CONF_REFRESH_TOKEN] == "r0"
