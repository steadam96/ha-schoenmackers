"""Serve and register the Schönmackers Lovelace module."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_YAML
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant
from homeassistant.helpers.start import async_at_started

from .const import CARD_URL, VERSION

_LOGGER = logging.getLogger(__name__)


def _build_resource_url(card_path: Path) -> str:
    """Build a cache-busting URL from the actual bundled JavaScript contents."""
    digest = hashlib.sha256(card_path.read_bytes()).hexdigest()[:12]
    return f"{CARD_URL}?v={VERSION}-{digest}"


async def async_setup_frontend(hass: HomeAssistant) -> None:
    """Serve the bundled JavaScript and schedule Lovelace registration."""
    card_path = Path(__file__).parent / "www" / "schoenmackers-waste-card.js"
    if not await hass.async_add_executor_job(card_path.is_file):
        _LOGGER.warning(
            "Die Schönmackers-Lovelace-Datei wurde nicht gefunden: %s", card_path
        )
        return

    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL, str(card_path), False)]
        )
    except Exception as err:  # noqa: BLE001 - frontend resources must not block setup
        _LOGGER.warning(
            "Die Schönmackers-JavaScript-Datei konnte nicht bereitgestellt werden: %s",
            err,
        )
        return

    # The integration version alone is not enough for cache busting during
    # development: the JavaScript can change without a manifest version bump.
    # Include a digest of the installed file so every frontend change gets a new
    # URL automatically, without asking users to edit Lovelace resources.
    resource_url = await hass.async_add_executor_job(_build_resource_url, card_path)

    async def _register_after_start(hass: HomeAssistant) -> None:
        await _async_register_lovelace_resource(hass, resource_url)

    # Resource storage must be modified after startup. Registering during early
    # setup can race with other integrations and overwrite the resource store.
    async_at_started(hass, _register_after_start)


def _same_resource_url(url: str, resource_url: str = CARD_URL) -> bool:
    """Compare resource paths while ignoring cache-busting query parameters."""
    return url.split("?", 1)[0] == resource_url


async def _async_register_lovelace_resource(
    hass: HomeAssistant, resource_url: str | None = None
) -> None:
    """Add or update the module in Lovelace storage after Home Assistant starts."""
    if resource_url is None:
        card_path = Path(__file__).parent / "www" / "schoenmackers-waste-card.js"
        if not await hass.async_add_executor_job(card_path.is_file):
            _LOGGER.warning(
                "Die Schönmackers-Lovelace-Datei wurde nicht gefunden: %s", card_path
            )
            return
        resource_url = await hass.async_add_executor_job(
            _build_resource_url, card_path
        )
    lovelace_data = hass.data.get(LOVELACE_DATA)
    resources = getattr(lovelace_data, "resources", None)

    if isinstance(resources, ResourceStorageCollection):
        try:
            # async_get_info() ensures the lazy-loaded collection is loaded before
            # async_items() is read, preserving all resources already in storage.
            await resources.async_get_info()
            existing = next(
                (
                    item
                    for item in resources.async_items()
                    if _same_resource_url(item.get("url", ""))
                ),
                None,
            )
            if existing is None:
                await resources.async_create_item(
                    {"res_type": "module", "url": resource_url}
                )
                _LOGGER.info(
                    "Schönmackers-Lovelace-Ressource automatisch hinzugefügt."
                )
                return

            updates = {}
            if existing.get("url") != resource_url:
                updates["url"] = resource_url
            if existing.get("type") != "module":
                updates["res_type"] = "module"
            if updates:
                await resources.async_update_item(existing["id"], updates)
                _LOGGER.info(
                    "Schönmackers-Lovelace-Ressource automatisch aktualisiert."
                )
            else:
                _LOGGER.debug(
                    "Schönmackers-Lovelace-Ressource ist bereits aktuell."
                )
            return
        except Exception as err:  # noqa: BLE001 - keep integration setup resilient
            _LOGGER.warning(
                "Die Schönmackers-Lovelace-Ressource konnte nicht automatisch "
                "registriert werden: %s. Es wird auf die Frontend-Fallback-"
                "Registrierung zurückgegriffen.",
                err,
            )
            add_extra_js_url(hass, resource_url)
            return

    if getattr(lovelace_data, "resource_mode", None) == MODE_YAML:
        yaml_items = resources.async_items() if resources is not None else []
        if any(_same_resource_url(item.get("url", "")) for item in yaml_items):
            _LOGGER.debug(
                "Schönmackers-Lovelace-Ressource ist bereits in YAML konfiguriert."
            )
            return
        _LOGGER.warning(
            "Lovelace verwendet den YAML-Ressourcenmodus. Bitte die Ressource "
            "%s mit type: module unter lovelace: resources in configuration.yaml "
            "eintragen.",
            resource_url,
        )
        return

    # This should only be needed if Lovelace storage is unavailable, e.g. in
    # recovery mode. It preserves the former best-effort loading behaviour.
    _LOGGER.warning(
        "Der Lovelace-Ressourcenspeicher ist nicht verfügbar. "
        "Schönmackers wird ersatzweise früh im Frontend registriert."
    )
    add_extra_js_url(hass, resource_url)
