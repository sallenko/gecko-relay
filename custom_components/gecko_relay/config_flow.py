"""Config flow for Gecko Relay."""

from ipaddress import AddressValueError, IPv4Address
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .address import address_toward, is_on_this_computer
from .const import (
    CONF_ADDRESS,
    CONF_BOX,
    CONF_SERVER,
    DEFAULT_SERVER,
    DOMAIN,
    GECKO_DOMAIN,
)

FIELDS = (CONF_BOX, CONF_ADDRESS, CONF_SERVER)


def _is_private(address: str) -> bool:
    try:
        return IPv4Address(address).is_private
    except AddressValueError:
        return False


class RelayConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the addresses."""

    VERSION = 1

    async def _errors(self, values: dict[str, str]) -> dict[str, str]:
        box, address = values[CONF_BOX], values[CONF_ADDRESS]
        if not _is_private(box):
            return {CONF_BOX: "bad_address"}
        if not _is_private(address):
            return {CONF_ADDRESS: "bad_address"}
        if not values[CONF_SERVER]:
            return {CONF_SERVER: "no_server"}
        if not await self.hass.async_add_executor_job(is_on_this_computer, address):
            return {CONF_ADDRESS: "not_on_this_computer"}
        if (
            self.hass.config_entries.async_entries(GECKO_DOMAIN)
            and await self.hass.async_add_executor_job(address_toward, box) == address
        ):
            return {CONF_ADDRESS: "address_shared"}
        return {}

    async def _step(
        self, step_id: str, user_input: dict[str, Any] | None, shown: dict[str, Any]
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            shown = {key: user_input[key].strip() for key in FIELDS}
            errors = await self._errors(shown)
            if not errors and step_id == "reconfigure":
                return self.async_update_reload_and_abort(
                    self._get_reconfigure_entry(), data=shown
                )
            if not errors:
                return self.async_create_entry(title="Gecko Relay", data=shown)
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(key): str for key in FIELDS}), shown
            ),
            errors=errors,
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add."""
        return await self._step("user", user_input, {CONF_SERVER: DEFAULT_SERVER})

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the addresses."""
        return await self._step(
            "reconfigure", user_input, dict(self._get_reconfigure_entry().data)
        )
