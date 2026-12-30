"""Sensors for Gecko Relay."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RelayConfigEntry
from .const import SOURCE_GECKO, SOURCE_LOCAL
from .entity import RelayEntity
from .relay import Relay


@dataclass(frozen=True, kw_only=True)
class RelaySensorDescription(SensorEntityDescription):
    """Describes a sensor."""

    value: Callable[[Relay], datetime | str | int | None]


SENSORS = (
    RelaySensorDescription(
        key="last_sync",
        translation_key="last_sync",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda relay: relay.state.last_sync,
    ),
    RelaySensorDescription(
        key="last_source",
        translation_key="last_source",
        device_class=SensorDeviceClass.ENUM,
        options=[SOURCE_GECKO, SOURCE_LOCAL],
        value=lambda relay: relay.state.last_source,
    ),
    RelaySensorDescription(
        key="connections",
        translation_key="connections",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda relay: relay.counters.connections,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RelayConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    async_add_entities(RelaySensor(entry, item) for item in SENSORS)


class RelaySensor(RelayEntity, SensorEntity):
    """A value from the relay."""

    entity_description: RelaySensorDescription

    @property
    def native_value(self) -> datetime | str | int | None:
        """Return the value."""
        return self.entity_description.value(self.relay)
