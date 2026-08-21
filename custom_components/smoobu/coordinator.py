"""Data coordinator for Smoobu reservations."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import OccupancyData, SmoobuClient, SmoobuError, calculate_occupancy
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
        except SmoobuError as error:
            raise UpdateFailed(str(error)) from error
        return calculate_occupancy(reservations, self.apartment_id, today)
