"""The AK Pellets Preisvergleich integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import CoreState, Event, HomeAssistant
from homeassistant.helpers import config_validation as cv

from .card_registration import JSModuleRegistration
from .const import DOMAIN
from .coordinator import AkPelletsConfigEntry, AkPelletsCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Register the bundled Lovelace card once per Home Assistant start."""
    registration = JSModuleRegistration(hass)

    async def _register_card(_event: Event | None = None) -> None:
        await registration.async_register()

    if hass.state == CoreState.running:
        await _register_card()
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _register_card)

    return True


async def async_setup_entry(hass: HomeAssistant, entry: AkPelletsConfigEntry) -> bool:
    """Set up AK Pellets from a config entry."""
    coordinator = AkPelletsCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AkPelletsConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove the card resource when the last config entry is deleted."""
    remaining = [
        existing
        for existing in hass.config_entries.async_entries(DOMAIN)
        if existing.entry_id != entry.entry_id
    ]
    if remaining:
        return

    await JSModuleRegistration(hass).async_unregister()


async def _async_reload_entry(hass: HomeAssistant, entry: AkPelletsConfigEntry) -> None:
    """Reload the integration when its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


__all__ = [
    "DOMAIN",
    "async_remove_entry",
    "async_setup",
    "async_setup_entry",
    "async_unload_entry",
]
