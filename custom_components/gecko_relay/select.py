"""Mode select for Gecko Relay."""

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import RelayConfigEntry
from .const import MODES
from .entity import RelayEntity

MODE = SelectEntityDescription(
    key="mode",
    translation_key="mode",
    options=MODES,
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RelayConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the select."""
    async_add_entities([RelayMode(entry, MODE)])


class RelayMode(RelayEntity, SelectEntity):
    """Who answers the box."""

    @property
    def current_option(self) -> str:
        """Return the mode."""
        return self.relay.state.mode

    async def async_select_option(self, option: str) -> None:
        """Change the mode."""
        await self.relay.set_mode(option)
