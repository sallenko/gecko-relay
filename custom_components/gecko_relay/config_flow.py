"""Config flow for Gecko Relay."""

from ipaddress import AddressValueError, IPv4Address
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONF_BOX, CONF_SERVER, DEFAULT_SERVER, DOMAIN


class RelayConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the address of the box."""

    VERSION = 1

    async def _step(
        self, step_id: str, user_input: dict[str, Any] | None, shown: dict[str, Any]
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            box = user_input[CONF_BOX].strip()
            server = user_input[CONF_SERVER].strip()
            shown = {CONF_BOX: box, CONF_SERVER: server}
            try:
                valid = IPv4Address(box).is_private
            except AddressValueError:
                valid = False
            if not valid:
                errors[CONF_BOX] = "bad_address"
            elif not server:
                errors[CONF_SERVER] = "no_server"
            elif step_id == "reconfigure":
                return self.async_update_reload_and_abort(
                    self._get_reconfigure_entry(), data=shown
                )
            else:
                return self.async_create_entry(title="Gecko Relay", data=shown)
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {vol.Required(CONF_BOX): str, vol.Required(CONF_SERVER): str}
                ),
                shown,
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
