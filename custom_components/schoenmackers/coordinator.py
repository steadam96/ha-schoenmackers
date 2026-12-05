"""Monthly data coordinator for Schönmackers collection calendars."""

from __future__ import annotations

from datetime import date, datetime
import logging
from zoneinfo import ZoneInfo

from aiohttp import ClientError
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .calendar_source import async_load_calendar
from .const import (
    CONF_ICS_URL,
    CONF_MUNICIPALITY,
    CONF_MUNICIPALITY_ID,
    CONF_DISTRICT_ID,
    CONF_STREET_ID,
    CONF_HOUSE_NUMBER_ID,
    DOMAIN,
)
from .event_sync import CalendarDiff, reconcile_events
from .ics_parser import WasteEvent
from .monthly_schedule import next_monthly_refresh

_LOGGER = logging.getLogger(__name__)
_STORAGE_VERSION = 1


def _serialize_temporal(value: date | datetime) -> dict[str, str | bool]:
    """Serialize a date or datetime without losing its original type."""
    return {"value": value.isoformat(), "is_datetime": isinstance(value, datetime)}


def _deserialize_temporal(value: dict[str, str | bool]) -> date | datetime:
    """Restore a date or datetime from persistent storage."""
    raw = str(value["value"])
    if value.get("is_datetime"):
        return datetime.fromisoformat(raw)
    return date.fromisoformat(raw)


def _serialize_events(events: list[WasteEvent]) -> list[dict]:
    return [
        {
            "uid": event.uid,
            "summary": event.summary,
            "description": event.description,
            "start": _serialize_temporal(event.start),
            "end": _serialize_temporal(event.end),
            "waste_type": event.waste_type,
        }
        for event in events
    ]


def _deserialize_events(items: list[dict]) -> list[WasteEvent]:
    return [
        WasteEvent(
            uid=str(item["uid"]),
            summary=str(item["summary"]),
            description=str(item.get("description", "")),
            start=_deserialize_temporal(item["start"]),
            end=_deserialize_temporal(item["end"]),
            waste_type=item.get("waste_type"),
        )
        for item in items
    ]


class SchoenmackersCoordinator(DataUpdateCoordinator[list[WasteEvent]]):
    """Fetch and reconcile the configured address calendar once per month."""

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

        self._store: Store[dict] = Store(
            hass, _STORAGE_VERSION, f"{DOMAIN}_{entry.entry_id}_calendar"
        )
        self._cache_checked = False
        self._force_refresh = False
        self._remove_monthly_listener = None
        self.last_diff: CalendarDiff | None = None
        self.last_refresh_error: str | None = None

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{self.municipality}",
            update_interval=None,
            always_update=False,
        )

    def async_start_monthly_refresh(self) -> None:
        """Schedule the next check for day 1 of the month at 04:00 local time."""
        self.async_stop_monthly_refresh()
        local_now = dt_util.now().astimezone(ZoneInfo(self.hass.config.time_zone))
        next_run = next_monthly_refresh(local_now)
        self._remove_monthly_listener = async_track_point_in_time(
            self.hass,
            self._async_handle_monthly_refresh,
            next_run,
        )
        _LOGGER.debug(
            "Nächster Schönmackers-Kalenderabgleich für %s: %s",
            self.municipality,
            next_run.isoformat(),
        )

    def async_stop_monthly_refresh(self) -> None:
        """Remove the scheduled monthly callback."""
        if self._remove_monthly_listener is not None:
            self._remove_monthly_listener()
            self._remove_monthly_listener = None

    async def _async_handle_monthly_refresh(self, now: datetime) -> None:
        """Run the monthly check and schedule the next calendar month."""
        self._remove_monthly_listener = None
        self._force_refresh = True
        _LOGGER.info(
            "Starte monatlichen Schönmackers-Kalenderabgleich für %s",
            self.municipality,
        )
        try:
            await self.async_request_refresh()
        finally:
            self._force_refresh = False
            self.async_start_monthly_refresh()

    async def _async_load_current_month_cache(self) -> list[WasteEvent] | None:
        """Reuse the stored calendar if a successful check already happened this month."""
        try:
            cached = await self._store.async_load()
        except Exception as err:  # noqa: BLE001 - corrupt cache must not block live setup
            _LOGGER.warning(
                "Gespeicherter Kalender für %s konnte nicht gelesen werden: %s",
                self.municipality,
                err,
            )
            return None

        if not cached or not cached.get("events") or not cached.get("last_checked"):
            return None

        try:
            last_checked = datetime.fromisoformat(cached["last_checked"])
            local_now = dt_util.now().astimezone(ZoneInfo(self.hass.config.time_zone))
            last_checked = last_checked.astimezone(local_now.tzinfo)
            if (last_checked.year, last_checked.month) != (local_now.year, local_now.month):
                return None
            return _deserialize_events(cached["events"])
        except (KeyError, TypeError, ValueError, OverflowError) as err:
            _LOGGER.warning(
                "Gespeicherter Kalender für %s ist ungültig und wird neu geladen: %s",
                self.municipality,
                err,
            )
            return None

    async def _async_save_cache(self, events: list[WasteEvent]) -> None:
        """Persist the latest successful event snapshot and check time."""
        try:
            await self._store.async_save(
                {
                    "last_checked": dt_util.now().isoformat(),
                    "events": _serialize_events(events),
                }
            )
        except Exception as err:  # noqa: BLE001 - cache failure must not invalidate fresh data
            _LOGGER.warning(
                "Kalendercache für %s konnte nicht gespeichert werden: %s",
                self.municipality,
                err,
            )

    async def _async_update_data(self) -> list[WasteEvent]:
        if not self._cache_checked:
            self._cache_checked = True
            if not self._force_refresh:
                cached_events = await self._async_load_current_month_cache()
                if cached_events:
                    self.last_diff = CalendarDiff(unchanged=len(cached_events))
                    _LOGGER.info(
                        "Verwende gespeicherten Schönmackers-Kalender für %s; "
                        "in diesem Monat wurde bereits erfolgreich geprüft (%s Termine)",
                        self.municipality,
                        len(cached_events),
                    )
                    return cached_events

        session = async_get_clientsession(self.hass)
        try:
            downloaded_events, source = await async_load_calendar(
                session,
                self.municipality,
                ZoneInfo(self.hass.config.time_zone),
                self.ics_url,
                self.selections,
            )
            previous = self.data if self.data is not None else []
            reconciled, diff = reconcile_events(previous, downloaded_events)
            self.last_diff = diff
            self.last_refresh_error = None

            if diff.has_changes:
                _LOGGER.info(
                    "Schönmackers-Kalender %s abgeglichen (%s): %s neu, %s geändert, "
                    "%s entfernt, %s unverändert",
                    self.municipality,
                    source,
                    diff.added,
                    diff.changed,
                    diff.removed,
                    diff.unchanged,
                )
            else:
                _LOGGER.info(
                    "Schönmackers-Kalender %s ist unverändert (%s Termine geprüft)",
                    self.municipality,
                    diff.unchanged,
                )

            await self._async_save_cache(reconciled)
            return reconciled

        except (ClientError, TimeoutError, ValueError, OSError) as err:
            self.last_refresh_error = str(err)
            if self.data:
                _LOGGER.warning(
                    "Monatlicher Kalenderabgleich für %s fehlgeschlagen; "
                    "die letzten gültigen %s Termine bleiben aktiv: %s",
                    self.municipality,
                    len(self.data),
                    err,
                )
                return self.data
            raise UpdateFailed(
                f"Kalender für {self.municipality} konnte nicht geladen werden: {err}"
            ) from err
