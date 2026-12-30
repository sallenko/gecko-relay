"""Shared entity code for Gecko Relay."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity, EntityDescription

from . import RelayConfigEntry
from .const import DOMAIN


class RelayEntity(Entity):
    """An entity that follows the relay."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: RelayConfigEntry, description: EntityDescription) -> None:
        """Initialize."""
        self.entity_description = description
        self.relay = entry.runtime_data.relay
        self._signal = entry.runtime_data.signal
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Gecko Relay",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Follow changes."""
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self._signal, self.async_write_ha_state)
        )
