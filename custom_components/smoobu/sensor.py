"""Smoobu reservation date sensors."""

from __future__ import annotations

from datetime import datetime, time, tzinfo

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .entity import SmoobuEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    """Set up next-arrival and next-departure sensors."""
    async_add_entities(
        [
            SmoobuDateSensor(
                entry.runtime_data,
                entry,
                "next_arrival",
                "Next arrival",
                "next_arrival",
                dt_util.get_time_zone(hass.config.time_zone),
            ),
            SmoobuDateSensor(
                entry.runtime_data,
                entry,
                "next_departure",
                "Next departure",
                "next_departure",
                dt_util.get_time_zone(hass.config.time_zone),
            ),
        ]
    )


class SmoobuDateSensor(SmoobuEntity, SensorEntity):
    """A reservation date represented as a Home Assistant timestamp."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator,
        entry,
        key: str,
        name: str,
        unique_suffix: str,
        timezone: tzinfo,
    ):
        super().__init__(coordinator, entry)
        self._key = key
        self._timezone = timezone
        self._attr_name = name
        self._attr_unique_id = f"{entry.entry_id}_{unique_suffix}"

    @property
    def native_value(self) -> datetime | None:
        value = getattr(self.coordinator.data, self._key)
        if value is None:
            return None
        return datetime.combine(value, time.min, tzinfo=self._timezone)
