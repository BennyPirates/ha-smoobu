"""Smoobu occupancy binary sensor."""

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import BinarySensorDeviceClass

from .entity import SmoobuEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    """Set up the apartment occupancy entity."""
    async_add_entities([SmoobuOccupancySensor(entry.runtime_data, entry)])


class SmoobuOccupancySensor(SmoobuEntity, BinarySensorEntity):
    """Whether the selected apartment is occupied by a reservation."""

    _attr_device_class = BinarySensorDeviceClass.OCCUPANCY
    _attr_name = "Occupied"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_occupied"

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.occupied

    @property
    def extra_state_attributes(self) -> dict[str, int | str | None]:
        reservation = self.coordinator.data.current_reservation
        return {"reservation_id": reservation.id if reservation else None}
