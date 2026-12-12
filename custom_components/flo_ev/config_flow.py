"""Config + reauth flow. The password is used once and never stored."""
from __future__ import annotations

from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .api import FloApi, FloAuthError, FloError
from .const import CONF_REFRESH_TOKEN, DOMAIN

# HA 2026.10+ types data_schema as probatio.Schema and aliases voluptuous to probatio at
# runtime; the type: ignore below covers the mismatch with the voluptuous stubs.
SCHEMA = vol.Schema({vol.Required("email"): str, vol.Required("password"): str})
REAUTH_SCHEMA = vol.Schema({vol.Required("password"): str})


class FloConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _login(self, email: str, password: str) -> FloApi | str:
        """Logged-in client, or the error key to show on the form."""
        # Private session (own connector and cookie jar) for the PingOne flow. Closing it is safe
        # because it shares nothing with Home Assistant's own sessions.
        session = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar())
        api = FloApi(session)
        try:
            await api.login(email, password)
        except FloAuthError:
            return "invalid_auth"
        except FloError:
            return "cannot_connect"
        finally:
            await session.close()
        return api

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input:
            await self.async_set_unique_id(user_input["email"].lower())
            self._abort_if_unique_id_configured()
            api = await self._login(user_input["email"], user_input["password"])
            if isinstance(api, str):
                errors["base"] = api
            else:
                return self.async_create_entry(
                    title=user_input["email"], data={CONF_REFRESH_TOKEN: api.refresh_token}
                )
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)  # type: ignore[arg-type]

    async def async_step_reauth(self, entry_data: Any) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input:
            # unique_id is the account e-mail; the title can be renamed by the user.
            api = await self._login(str(entry.unique_id), user_input["password"])
            if isinstance(api, str):
                errors["base"] = api
            else:
                return self.async_update_reload_and_abort(
                    entry, data={**entry.data, CONF_REFRESH_TOKEN: api.refresh_token}
                )
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=REAUTH_SCHEMA, errors=errors,  # type: ignore[arg-type]
        )
