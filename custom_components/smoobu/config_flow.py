"""Config flow for Smoobu."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Apartment, SmoobuAuthError, SmoobuClient, SmoobuError
from .const import (
    CONF_APARTMENT_ID,
    CONF_APARTMENT_NAME,
    CONF_API_KEY,
    CONF_API_SECRET,
    DOMAIN,
)


class SmoobuConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle Smoobu setup."""

    VERSION = 1

    def __init__(self) -> None:
        self._client: SmoobuClient | None = None
        self._credentials: dict[str, str] = {}
        self._apartments: list[Apartment] = []

    async def async_step_user(self, user_input: dict | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._client = SmoobuClient(
                async_get_clientsession(self.hass),
                user_input[CONF_API_KEY],
                user_input[CONF_API_SECRET],
            )
            try:
                self._apartments = await self._client.async_get_apartments()
            except SmoobuAuthError:
                errors["base"] = "invalid_auth"
            except SmoobuError:
                errors["base"] = "cannot_connect"
            else:
                if not self._apartments:
                    errors["base"] = "no_apartments"
                else:
                    self._credentials = user_input
                    return await self.async_step_apartment()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_KEY): str,
                    vol.Required(CONF_API_SECRET): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_apartment(self, user_input: dict | None = None) -> FlowResult:
        if user_input is not None:
            apartment_id = int(user_input[CONF_APARTMENT_ID])
            apartment = next(
                apartment
                for apartment in self._apartments
                if apartment.id == apartment_id
            )
            await self.async_set_unique_id(f"apartment_{apartment.id}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=apartment.name,
                data={
                    **self._credentials,
                    CONF_APARTMENT_ID: apartment.id,
                    CONF_APARTMENT_NAME: apartment.name,
                },
            )

        return self.async_show_form(
            step_id="apartment",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_APARTMENT_ID): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": str(apartment.id), "label": apartment.name}
                                for apartment in self._apartments
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Return the options flow factory."""
        return None
