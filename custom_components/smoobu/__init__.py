"""Smoobu Home Assistant integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SmoobuClient
from .const import CONF_APARTMENT_ID, CONF_API_KEY, CONF_API_SECRET, PLATFORMS
from .coordinator import SmoobuCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Smoobu from a config entry."""
    client = SmoobuClient(
        async_get_clientsession(hass),
        entry.data[CONF_API_KEY],
        entry.data[CONF_API_SECRET],
    )
    coordinator = SmoobuCoordinator(hass, client, int(entry.data[CONF_APARTMENT_ID]))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Smoobu config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
