"""Tautulli Extended integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import CONF_API_KEY, CONF_LANGUAGE, CONF_URL, DOMAIN, LEGACY_LANGUAGE
from .sensor import TautulliCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Tautulli Extended from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    coordinator = TautulliCoordinator(
        hass, entry.data[CONF_URL], entry.data[CONF_API_KEY]
    )
    await coordinator.async_config_entry_first_refresh()
    coordinator.names = await async_get_translations(
        hass,
        entry.data.get(CONF_LANGUAGE, LEGACY_LANGUAGE),
        "entity",
        [DOMAIN],
    )
    hass.data[DOMAIN][entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, ["sensor"])
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok
