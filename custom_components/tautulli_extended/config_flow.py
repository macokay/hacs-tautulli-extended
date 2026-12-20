"""Config flow for Tautulli Extended."""

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
)

from .const import (
    CONF_API_KEY,
    CONF_LANGUAGE,
    CONF_URL,
    DOMAIN,
    LANGUAGES,
    LEGACY_LANGUAGE,
    default_language,
)

LANGUAGE = SelectSelector(
    SelectSelectorConfig(
        options=[
            SelectOptionDict(value=code, label=name) for code, name in LANGUAGES.items()
        ]
    )
)


class TautulliExtendedConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Tautulli Extended."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors = {}

        if user_input is not None:
            url = user_input[CONF_URL].rstrip("/")
            api_key = user_input[CONF_API_KEY]

            # Use URL as unique ID to prevent duplicates for same server
            await self.async_set_unique_id(url)
            self._abort_if_unique_id_configured()

            # Validate connection by calling get_tautulli_info
            if await self._test_connection(url, api_key):
                return self.async_create_entry(
                    title="Tautulli Extended",
                    data={
                        CONF_URL: url,
                        CONF_API_KEY: api_key,
                        CONF_LANGUAGE: user_input[CONF_LANGUAGE],
                    },
                )
            errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_URL): str,
                    vol.Required(CONF_API_KEY): str,
                    vol.Required(
                        CONF_LANGUAGE, default=default_language(self.hass)
                    ): LANGUAGE,
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Change the URL or API key of an existing entry."""
        entry = self._get_reconfigure_entry()
        errors = {}

        if user_input is not None:
            url = user_input[CONF_URL].rstrip("/")
            # An empty API key keeps the current one
            api_key = user_input.get(CONF_API_KEY) or entry.data[CONF_API_KEY]

            if url != entry.data[CONF_URL]:
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()

            if await self._test_connection(url, api_key):
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=url,
                    data={
                        CONF_URL: url,
                        CONF_API_KEY: api_key,
                        CONF_LANGUAGE: user_input[CONF_LANGUAGE],
                    },
                )
            errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_URL, default=entry.data[CONF_URL]): str,
                    vol.Optional(CONF_API_KEY): str,
                    vol.Required(
                        CONF_LANGUAGE,
                        default=entry.data.get(CONF_LANGUAGE, LEGACY_LANGUAGE),
                    ): LANGUAGE,
                }
            ),
            errors=errors,
        )

    async def _test_connection(self, url: str, api_key: str) -> bool:
        """Test if we can connect to Tautulli."""
        session = async_get_clientsession(self.hass)
        try:
            resp = await session.get(
                f"{url}/api/v2",
                params={"apikey": api_key, "cmd": "get_tautulli_info"},
                timeout=aiohttp.ClientTimeout(total=10),
            )
            resp.raise_for_status()
            data = await resp.json(content_type=None)
            return data.get("response", {}).get("result") == "success"
        except (aiohttp.ClientError, TimeoutError):
            return False
