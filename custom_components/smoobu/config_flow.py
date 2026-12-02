"""Config flow for Smoobu."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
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

CREDENTIALS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_KEY): str,
        vol.Required(CONF_API_SECRET): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
        ),
    }
)


class SmoobuConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle Smoobu setup."""

    VERSION = 1

    def __init__(self) -> None:
        self._client: SmoobuClient | None = None
        self._credentials: dict[str, str] = {}
        self._apartments: list[Apartment] = []

    async def _async_validate(self, user_input: dict) -> str | None:
        """Check credentials; return an error key or None."""
        self._client = SmoobuClient(
            async_get_clientsession(self.hass),
            user_input[CONF_API_KEY],
            user_input[CONF_API_SECRET],
        )
        try:
            self._apartments = await self._client.async_get_apartments()
        except SmoobuAuthError:
            return "invalid_auth"
        except SmoobuError:
            return "cannot_connect"
        if not self._apartments:
            return "no_apartments"
        return None

    async def async_step_user(self, user_input: dict | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._async_validate(user_input)
            if error is None:
                self._credentials = user_input
                return await self.async_step_apartment()
            errors["base"] = error

        return self.async_show_form(
            step_id="user", data_schema=CREDENTIALS_SCHEMA, errors=errors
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

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> FlowResult:
        """Smoobu rejected the stored credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict | None = None
    ) -> FlowResult:
        """Ask for a new Label and Secret."""
        return await self._async_step_new_credentials(
            "reauth_confirm", self._get_reauth_entry(), user_input
        )

    async def async_step_reconfigure(
        self, user_input: dict | None = None
    ) -> FlowResult:
        """Replace the Label and Secret of a working entry."""
        return await self._async_step_new_credentials(
            "reconfigure", self._get_reconfigure_entry(), user_input
        )

    async def _async_step_new_credentials(
        self,
        step_id: str,
        entry: config_entries.ConfigEntry,
        user_input: dict | None,
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._async_validate(user_input)
            apartment_id = int(entry.data[CONF_APARTMENT_ID])
            if error is None and all(a.id != apartment_id for a in self._apartments):
                error = "apartment_missing"
            if error is None:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_API_KEY: user_input[CONF_API_KEY],
                        CONF_API_SECRET: user_input[CONF_API_SECRET],
                    },
                )
            errors["base"] = error

        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                CREDENTIALS_SCHEMA, {CONF_API_KEY: entry.data.get(CONF_API_KEY)}
            ),
            description_placeholders={"apartment": entry.title},
            errors=errors,
        )
