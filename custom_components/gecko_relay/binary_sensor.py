"""Binary sensors for Gecko Relay."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from . import RelayConfigEntry
from .entity import RelayEntity
from .relay import Relay


@dataclass(frozen=True, kw_only=True)
class RelayBinaryDescription(BinarySensorEntityDescription):
    """Describes a binary sensor."""

    value: Callable[[Relay], bool | None]


BINARY_SENSORS = (
    RelayBinaryDescription(
        key="server",
        translation_key="server",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        value=lambda relay: relay.server_ok,
    ),
    RelayBinaryDescription(
        key="box",
        translation_key="box",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        value=lambda relay: relay.box_ok,
    ),
    RelayBinaryDescription(
        key="clock",
        translation_key="clock",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda relay: relay.clock_ok(),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RelayConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    async_add_entities(RelayBinarySensor(entry, item) for item in BINARY_SENSORS)


class RelayBinarySensor(RelayEntity, BinarySensorEntity):
    """An on/off value from the relay."""

    entity_description: RelayBinaryDescription

    async def async_added_to_hass(self) -> None:
        """Also look every 30 seconds: silence sends no signal."""
        await super().async_added_to_hass()

        @callback
        def update(_now: datetime) -> None:
            self.async_write_ha_state()

        self.async_on_remove(
            async_track_time_interval(self.hass, update, timedelta(seconds=30))
        )

    @property
    def is_on(self) -> bool | None:
        """Return the value."""
        return self.entity_description.value(self.relay)
