"""Config + reauth flow. The password is used once and never stored."""
from __future__ import annotations

from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .api import FloApi, FloAuthError, FloError
from .const import CONF_REFRESH_TOKEN, DOMAIN

SCHEMA = vol.Schema({vol.Required("email"): str, vol.Required("password"): str})


class FloConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _login(self, user_input: dict[str, Any]) -> tuple[FloApi | None, str | None]:
        # Private session (own connector and cookie jar) for the PingOne flow. Closing it is safe
        # because it shares nothing with Home Assistant's own sessions.
        session = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar())
        api = FloApi(session)
        try:
            await api.login(user_input["email"], user_input["password"])
        except FloAuthError:
            return None, "invalid_auth"
        except FloError:
            return None, "cannot_connect"
        finally:
            await session.close()
        return api, None

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input:
            await self.async_set_unique_id(user_input["email"].lower())
            self._abort_if_unique_id_configured()
            api, err = await self._login(user_input)
            if api:
                return self.async_create_entry(
                    title=user_input["email"], data={CONF_REFRESH_TOKEN: api.refresh_token}
                )
            errors["base"] = err
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)

    async def async_step_reauth(self, entry_data) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input:
            api, err = await self._login({"email": entry.unique_id,"password": user_input["password"]})
            if api:
                return self.async_update_reload_and_abort(
                    entry, data={**entry.data, CONF_REFRESH_TOKEN: api.refresh_token}
                )
            errors["base"] = err
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({vol.Required("password"): str}), errors=errors
        )
