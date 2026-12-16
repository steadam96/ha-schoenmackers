"""Schönmackers waste collection calendar integration."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .const import CARD_URL, DOMAIN, PLATFORMS, VERSION
from .coordinator import SchoenmackersConfigEntry, SchoenmackersCoordinator
from .reminder_manager import ReminderManager

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the optional Lovelace card so no manual copy to /config/www is needed."""
    card = Path(__file__).parent / "www" / "schoenmackers-waste-card.js"
    try:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig

        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL, str(card), False)]
        )
        add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    except Exception as err:  # noqa: BLE001 - the card is optional, never block the integration
        _LOGGER.warning("Die Schönmackers-Lovelace-Karte konnte nicht bereitgestellt werden: %s", err)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: SchoenmackersConfigEntry) -> bool:
    """Set up a Schönmackers config entry."""
    coordinator = SchoenmackersCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.reminders = ReminderManager(hass, entry, coordinator)

    # Timer werden beim Entladen (auch nach einem Fehler während des Setups) abgeräumt.
    entry.async_on_unload(coordinator.async_stop_scheduling)
    entry.async_on_unload(coordinator.reminders.async_stop)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_remove_legacy_device(hass, coordinator, entry)

    coordinator.async_start_scheduling()
    await coordinator.reminders.async_start()
    return True


async def _async_options_updated(hass: HomeAssistant, entry: SchoenmackersConfigEntry) -> None:
    """Reload so changed reminder options take effect (uses the cache, no download)."""
    await hass.config_entries.async_reload(entry.entry_id)


def _async_remove_legacy_device(
    hass: HomeAssistant, coordinator: SchoenmackersCoordinator, entry: SchoenmackersConfigEntry
) -> None:
    """Remove the pre-0.5.1 per-municipality device once all its entities moved away."""
    device_registry = dr.async_get(hass)
    legacy = device_registry.async_get_device_by_identifier(
        coordinator.legacy_device_identifier, entry.entry_id
    )
    if legacy is None:
        return
    entities = er.async_entries_for_device(
        er.async_get(hass), legacy.id, include_disabled_entities=True
    )
    if not entities:
        device_registry.async_remove_device(legacy.id)


async def async_unload_entry(hass: HomeAssistant, entry: SchoenmackersConfigEntry) -> bool:
    """Unload a config entry; timers are cleaned up through async_on_unload."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: SchoenmackersConfigEntry) -> bool:
    """Migrate older entries while preserving their PDF/direct-ICS fallback."""
    if entry.version == 1:
        hass.config_entries.async_update_entry(entry, version=2)
        return True
    return entry.version == 2
