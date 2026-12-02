"""Data coordinator for Smoobu reservations."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    Guest,
    OccupancyData,
    SmoobuAuthError,
    SmoobuClient,
    SmoobuError,
    calculate_occupancy,
)
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class SmoobuCoordinator(DataUpdateCoordinator[OccupancyData]):
    """Fetch reservations and expose derived occupancy data."""

    def __init__(
        self, hass: HomeAssistant, client: SmoobuClient, apartment_id: int
    ) -> None:
        super().__init__(
            hass,
            logger=_LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client
        self.apartment_id = apartment_id

    async def _async_update_data(self) -> OccupancyData:
        today = dt_util.now().date()
        try:
            reservations = await self.client.async_get_reservations(
                self.apartment_id, today
            )
        except SmoobuAuthError as error:
            raise ConfigEntryAuthFailed(str(error)) from error
        except SmoobuError as error:
            raise UpdateFailed(str(error)) from error
        data = calculate_occupancy(reservations, self.apartment_id, today)
        guest_records: list[Guest] = []
        for reservation in data.upcoming_reservations:
            if reservation.guest_id is not None:
                try:
                    guest_records.append(
                        await self.client.async_get_guest(reservation.guest_id)
                    )
                    continue
                except SmoobuError as error:
                    _LOGGER.warning(
                        "Unable to fetch guest %s: %s", reservation.guest_id, error
                    )
            guest_records.append(
                Guest(
                    id=reservation.guest_id or reservation.id,
                    first_name=reservation.guest_name,
                )
            )

        messages = ()
        if data.focus_reservation is not None:
            try:
                messages = tuple(
                    await self.client.async_get_messages(data.focus_reservation.id)
                )
            except SmoobuError as error:
                _LOGGER.warning(
                    "Unable to fetch messages for reservation %s: %s",
                    data.focus_reservation.id,
                    error,
                )
        return replace(
            data,
            guest_records=tuple(guest_records),
            messages=messages,
        )
