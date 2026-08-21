"""Shared entity helpers for Smoobu."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SmoobuCoordinator


class SmoobuEntity(CoordinatorEntity[SmoobuCoordinator]):
    """Base entity for one Smoobu apartment."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SmoobuCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": entry.title,
            "manufacturer": "Smoobu",
            "configuration_url": "https://login.smoobu.com/",
        }
