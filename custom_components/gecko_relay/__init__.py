"""Gecko Relay: sits between an in.touch2 box and Gecko's server."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .address import address_toward
from .clock import clock_is_synchronized
from .const import (
    CONF_ADDRESS,
    CONF_BOX,
    CONF_SERVER,
    DOMAIN,
    GECKO_DOMAIN,
    MODE_GECKO_FIRST,
    MODES,
    PORT,
)
from .relay import Relay, State

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SELECT, Platform.SENSOR]


@dataclass
class RelayData:
    """What the entities need."""

    relay: Relay
    signal: str


type RelayConfigEntry = ConfigEntry[RelayData]


def _store(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{DOMAIN}.{entry_id}", private=True)


def _load(saved: dict[str, Any] | None) -> State:
    if not saved:
        return State()
    mode = saved.get("mode")
    return State(
        mode=mode if mode in MODES else MODE_GECKO_FIRST,
        hello=bytes.fromhex(saved["hello"]) if saved.get("hello") else None,
        sunday=7 if saved.get("sunday") == 7 else 0,
        last_sync=dt_util.parse_datetime(saved.get("last_sync") or ""),
        last_source=saved.get("last_source"),
    )


async def async_setup_entry(hass: HomeAssistant, entry: RelayConfigEntry) -> bool:
    """Start the relay."""
    address = entry.data.get(CONF_ADDRESS)
    if address is None:
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="address_missing"
        )
    if (
        hass.config_entries.async_entries(GECKO_DOMAIN)
        and await hass.async_add_executor_job(address_toward, entry.data[CONF_BOX])
        == address
    ):
        raise ConfigEntryError(
            translation_domain=DOMAIN, translation_key="address_shared"
        )
    store = _store(hass, entry.entry_id)
    state = _load(await store.async_load())
    signal = f"{DOMAIN}_{entry.entry_id}"

    def to_save() -> dict[str, Any]:
        return {
            "mode": state.mode,
            "hello": state.hello.hex() if state.hello else None,
            "sunday": state.sunday,
            "last_sync": state.last_sync.isoformat() if state.last_sync else None,
            "last_source": state.last_source,
        }

    @callback
    def save() -> None:
        store.async_delay_save(to_save, 1)

    @callback
    def changed() -> None:
        async_dispatcher_send(hass, signal)

    relay = Relay(
        address=address,
        box=entry.data[CONF_BOX],
        server=entry.data[CONF_SERVER],
        port=PORT,
        now=dt_util.now,
        clock_ok=clock_is_synchronized,
        changed=changed,
        save=save,
        state=state,
    )
    try:
        await relay.start()
    except OSError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="address_not_free",
            translation_placeholders={"address": address, "port": str(PORT)},
        ) from err

    async def stop() -> None:
        await relay.stop()
        await store.async_save(to_save())

    entry.async_on_unload(stop)
    entry.runtime_data = RelayData(relay, signal)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RelayConfigEntry) -> bool:
    """Stop the relay."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: RelayConfigEntry) -> None:
    """Remove what was saved."""
    await _store(hass, entry.entry_id).async_remove()
