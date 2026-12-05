"""Data coordinator for Schönmackers collection calendars."""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_ICS_URL,
    CONF_MUNICIPALITY,
    CONF_MUNICIPALITY_ID,
    CONF_DISTRICT_ID,
    CONF_STREET_ID,
    CONF_HOUSE_NUMBER_ID,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .ics_parser import WasteEvent
from .calendar_source import async_load_calendar

_LOGGER = logging.getLogger(__name__)


class SchoenmackersCoordinator(DataUpdateCoordinator[list[WasteEvent]]):
    """Fetch and parse the configured address calendar."""

    def __init__(self, hass: HomeAssistant, entry) -> None:
        self.municipality: str = entry.data[CONF_MUNICIPALITY]
        self.ics_url: str = entry.data.get(CONF_ICS_URL, "").strip() or None
        self.selections = {
            "f_id_kommune": entry.data.get(CONF_MUNICIPALITY_ID),
            "f_id_bezirk": entry.data.get(CONF_DISTRICT_ID),
            "f_id_strasse": entry.data.get(CONF_STREET_ID),
            "f_id_strasse_hnr": entry.data.get(CONF_HOUSE_NUMBER_ID),
        }
        self.unique_suffix = "_".join(
            value for value in self.selections.values() if value
        ) or self.municipality.casefold()
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{self.municipality}",
            update_interval=DEFAULT_SCAN_INTERVAL,
        )

    async def _async_update_data(self) -> list[WasteEvent]:
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        session = async_get_clientsession(self.hass)
        try:
            events, source = await async_load_calendar(
                session,
                self.municipality,
                ZoneInfo(self.hass.config.time_zone),
                self.ics_url,
                self.selections,
            )
            _LOGGER.debug(
                "Loaded %s events for %s from %s (%s classified)",
                len(events), self.municipality, source,
                sum(event.waste_type is not None for event in events),
            )
            return events
        except (ClientError, TimeoutError, ValueError, OSError) as err:
            raise UpdateFailed(
                f"Kalender für {self.municipality} konnte nicht geladen werden: {err}"
            ) from err
