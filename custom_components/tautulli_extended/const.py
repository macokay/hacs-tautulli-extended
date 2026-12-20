"""Constants for Tautulli Extended."""

from homeassistant.core import HomeAssistant

DOMAIN = "tautulli_extended"
CONF_URL = "url"
CONF_API_KEY = "api_key"
CONF_LANGUAGE = "language"
LANGUAGES = {"en": "English", "da": "Dansk"}
# Entries made before the language choice existed have English names
LEGACY_LANGUAGE = "en"
SCAN_INTERVAL_SECONDS = 60
PLAYS_INTERVAL_SECONDS = 900  # play history changes slowly, fetch it less often


def default_language(hass: HomeAssistant) -> str:
    """Use the language of Home Assistant when it is supported, otherwise English."""
    language = hass.config.language.split("-")[0]
    return language if language in LANGUAGES else "en"
