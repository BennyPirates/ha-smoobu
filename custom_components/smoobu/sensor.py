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
            SmoobuRentalStatusSensor(entry.runtime_data, entry),
            SmoobuGuestCountSensor(entry.runtime_data, entry),
            SmoobuReservationsSensor(entry.runtime_data, entry),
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


class SmoobuRentalStatusSensor(SmoobuEntity, SensorEntity):
    """Human-readable rental state; the binary sensor remains automation-friendly."""

    _attr_icon = "mdi:home-outline"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_name = "Rental status"
        self._attr_unique_id = f"{entry.entry_id}_rental_status"

    @property
    def native_value(self) -> str:
        """Return a clear status instead of Home Assistant's 'Detected' text."""
        return "Rented out" if self.coordinator.data.occupied else "Vacant"

    @property
    def icon(self) -> str:
        """Use a distinct icon for each rental state."""
        return (
            "mdi:home-account" if self.coordinator.data.occupied else "mdi:home-outline"
        )


class SmoobuGuestCountSensor(SmoobuEntity, SensorEntity):
    """Number of guests in the currently active reservation."""

    _attr_icon = "mdi:account-group"
    _attr_native_unit_of_measurement = "guests"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_name = "Guests"
        self._attr_unique_id = f"{entry.entry_id}_guests"

    @property
    def native_value(self) -> int:
        """Return only guests from the active Smoobu reservation."""
        reservation = self.coordinator.data.current_reservation
        return reservation.guest_count if reservation else 0

    @property
    def extra_state_attributes(self) -> dict[str, int | str | None]:
        reservation = self.coordinator.data.current_reservation
        return {
            "guest_name": reservation.guest_name if reservation else None,
            "adults": reservation.adults if reservation else 0,
            "children": reservation.children if reservation else 0,
            "reservation_id": reservation.id if reservation else None,
        }


class SmoobuReservationsSensor(SmoobuEntity, SensorEntity):
    """Expose the current and next two reservations as structured attributes."""

    _attr_icon = "mdi:calendar-multiple"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator, entry)
        self._attr_name = "Upcoming reservations"
        self._attr_unique_id = f"{entry.entry_id}_upcoming_reservations"

    @property
    def native_value(self) -> int:
        """Return how many current/future reservations are available."""
        return len(self.coordinator.data.upcoming_reservations)

    @property
    def extra_state_attributes(self) -> dict[str, list[dict[str, int | str | None]]]:
        return {
            "reservations": [
                {
                    "id": reservation.id,
                    "name": reservation.guest_name or "Guest",
                    "arrival": reservation.arrival.isoformat(),
                    "departure": reservation.departure.isoformat(),
                    "guests": reservation.guest_count,
                    "adults": reservation.adults,
                    "children": reservation.children,
                }
                for reservation in self.coordinator.data.upcoming_reservations
            ]
        }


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
