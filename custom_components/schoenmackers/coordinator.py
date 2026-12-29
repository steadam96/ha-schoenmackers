"""Data coordinator for Schönmackers collection calendars.

The calendar is fetched once per month (day 1, 04:00 local time). Besides that
the coordinator provides a daily tick at 00:00:05 so entities that depend on
"today" (next pickup, days until, ...) are refreshed without any network access,
and a retry timer for failed monthly checks.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import logging

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_time,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .calendar_cache import deserialize_events, is_same_month, serialize_events
from .calendar_source import async_load_calendar
from .const import (
    CONF_DISTRICT,
    CONF_DISTRICT_ID,
    CONF_HOUSE_NUMBER,
    CONF_HOUSE_NUMBER_ID,
    CONF_ICS_URL,
    CONF_MUNICIPALITY,
    CONF_MUNICIPALITY_ID,
    CONF_STREET,
    CONF_STREET_ID,
    DOMAIN,
    ICS_LANDING_PAGE,
)
from .event_sync import CalendarDiff, reconcile_events
from .ics_parser import WasteEvent
from .monthly_schedule import next_monthly_refresh

_LOGGER = logging.getLogger(__name__)
_STORAGE_VERSION = 1
RETRY_DELAY = timedelta(hours=3)


type SchoenmackersConfigEntry = ConfigEntry[SchoenmackersCoordinator]


class SchoenmackersCoordinator(DataUpdateCoordinator[list[WasteEvent]]):
    """Fetch and reconcile the configured address calendar once per month."""

    def __init__(self, hass: HomeAssistant, entry: SchoenmackersConfigEntry) -> None:
        self.municipality: str = entry.data[CONF_MUNICIPALITY]
        self.district: str = entry.data.get(CONF_DISTRICT, "") or ""
        self.street: str = entry.data.get(CONF_STREET, "") or ""
        self.house_number: str = entry.data.get(CONF_HOUSE_NUMBER, "") or ""
        self.ics_url: str | None = entry.data.get(CONF_ICS_URL, "").strip() or None
        self.selections = {
            "f_id_kommune": entry.data.get(CONF_MUNICIPALITY_ID),
            "f_id_bezirk": entry.data.get(CONF_DISTRICT_ID),
            "f_id_strasse": entry.data.get(CONF_STREET_ID),
            "f_id_strasse_hnr": entry.data.get(CONF_HOUSE_NUMBER_ID),
        }
        self.unique_suffix = "_".join(
            value for value in self.selections.values() if value
        ) or self.municipality.casefold()

        address = " ".join(part for part in (self.street, self.house_number) if part)
        self.address: str = address
        self.device_name: str = f"Schönmackers {self.municipality}" + (
            f" – {address}" if address else ""
        )
        # Bis 0.5.0 gab es pro Gemeinde (nicht pro Adresse) ein Gerät.
        self.legacy_device_identifier = (DOMAIN, self.municipality.casefold())

        self._store: Store[dict] = Store(
            hass, _STORAGE_VERSION, f"{DOMAIN}_{entry.entry_id}_calendar"
        )
        self._stopped = True
        self._remove_monthly_listener = None
        self._remove_daily_listener = None
        self._remove_retry_listener = None

        self.last_diff: CalendarDiff | None = None
        self.last_refresh_error: str | None = None
        self.last_checked: datetime | None = None
        self.source: str | None = None
        self.source_notes: list[str] = []
        self.from_cache: bool = False
        self.reminders = None  # ReminderManager, set up in __init__.py

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{self.municipality}",
            update_interval=None,
            # Diagnose-Entitäten sollen auch bei unveränderten Terminen den neuen
            # Abgleichzeitpunkt erhalten. Identische States erzeugen in Home
            # Assistant trotzdem keine state_changed-Ereignisse.
            always_update=True,
        )

    @property
    def device_info(self) -> DeviceInfo:
        """One device per configured address."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.unique_suffix)},
            name=self.device_name,
            manufacturer="Schönmackers Umweltdienste",
            model="Abfallkalender",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=ICS_LANDING_PAGE,
        )

    # ------------------------------------------------------------------ timers

    @callback
    def async_start_scheduling(self) -> None:
        """Start monthly check and daily tick."""
        self.async_stop_scheduling()
        self._stopped = False
        self._schedule_monthly()
        self._remove_daily_listener = async_track_time_change(
            self.hass, self._async_daily_tick, hour=0, minute=0, second=5
        )
        # The first refresh runs before scheduling during config-entry setup.
        # If it failed and used the cache, register its retry now that timers run.
        if self.last_refresh_error is not None:
            self._schedule_retry()

    @callback
    def async_stop_scheduling(self) -> None:
        """Cancel all timers."""
        self._stopped = True
        for attribute in (
            "_remove_monthly_listener",
            "_remove_daily_listener",
            "_remove_retry_listener",
        ):
            remover = getattr(self, attribute)
            if remover is not None:
                remover()
                setattr(self, attribute, None)

    @callback
    def _schedule_monthly(self) -> None:
        if self._stopped:
            return
        next_run = next_monthly_refresh(dt_util.now())
        self._remove_monthly_listener = async_track_point_in_time(
            self.hass, self._async_handle_monthly_refresh, next_run
        )
        _LOGGER.debug(
            "Nächster Schönmackers-Kalenderabgleich für %s: %s",
            self.municipality,
            next_run.isoformat(),
        )

    async def _async_handle_monthly_refresh(self, now: datetime) -> None:
        self._remove_monthly_listener = None
        _LOGGER.info("Starte monatlichen Schönmackers-Kalenderabgleich für %s", self.municipality)
        try:
            await self.async_request_refresh()
        finally:
            self._schedule_monthly()

    @callback
    def _async_daily_tick(self, now: datetime) -> None:
        """Re-evaluate everything that depends on the current date."""
        self.async_update_listeners()

    @callback
    def _schedule_retry(self) -> None:
        if self._stopped:
            return
        self._cancel_retry()
        self._remove_retry_listener = async_call_later(
            self.hass, RETRY_DELAY, self._async_retry
        )

    @callback
    def _cancel_retry(self) -> None:
        if self._remove_retry_listener is not None:
            self._remove_retry_listener()
            self._remove_retry_listener = None

    async def _async_retry(self, now: datetime) -> None:
        self._remove_retry_listener = None
        _LOGGER.info("Wiederholter Schönmackers-Abgleich für %s", self.municipality)
        await self.async_request_refresh()

    # ------------------------------------------------------------------- cache

    async def _async_load_cache(
        self,
    ) -> tuple[list[WasteEvent], datetime, str | None, list[str]] | None:
        """Return (events, last_checked, source, notes) from storage, whatever its age."""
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
            if last_checked.tzinfo is None:
                last_checked = last_checked.replace(tzinfo=dt_util.get_default_time_zone())
            return (
                deserialize_events(cached["events"]),
                last_checked,
                cached.get("source"),
                list(cached.get("notes") or []),
            )
        except (KeyError, TypeError, ValueError, OverflowError) as err:
            _LOGGER.warning(
                "Gespeicherter Kalender für %s ist ungültig und wird neu geladen: %s",
                self.municipality,
                err,
            )
            return None

    async def _async_save_cache(
        self, events: list[WasteEvent], source: str, notes: list[str]
    ) -> None:
        try:
            await self._store.async_save(
                {
                    "last_checked": dt_util.now().isoformat(),
                    "source": source,
                    "notes": notes,
                    "events": serialize_events(events),
                }
            )
        except Exception as err:  # noqa: BLE001 - cache failure must not invalidate fresh data
            _LOGGER.warning(
                "Kalendercache für %s konnte nicht gespeichert werden: %s",
                self.municipality,
                err,
            )

    def _use_cache(
        self, cached: tuple[list[WasteEvent], datetime, str | None, list[str]]
    ) -> list[WasteEvent]:
        events, last_checked, source, notes = cached
        self.last_checked = last_checked
        self.source = source or "ICS"
        self.source_notes = notes
        self.from_cache = True
        return events

    # ------------------------------------------------------------------ update

    async def _async_update_data(self) -> list[WasteEvent]:
        cached = None
        if self.data is None:
            # Erster Abruf nach dem Start: im selben Monat reicht der Cache.
            cached = await self._async_load_cache()
            if cached is not None and is_same_month(cached[1], dt_util.now()):
                events = self._use_cache(cached)
                self.last_diff = CalendarDiff(unchanged=len(events))
                self.last_refresh_error = None
                _LOGGER.info(
                    "Verwende gespeicherten Schönmackers-Kalender für %s; "
                    "in diesem Monat wurde bereits erfolgreich geprüft (%s Termine)",
                    self.municipality,
                    len(events),
                )
                return events

        session = async_get_clientsession(self.hass)
        try:
            downloaded_events, source, notes = await async_load_calendar(
                session,
                self.municipality,
                dt_util.get_default_time_zone(),
                self.ics_url,
                self.selections,
                hints=tuple(hint for hint in (self.district, self.street) if hint),
            )
        except (ClientError, TimeoutError, ValueError, OSError) as err:
            self.last_refresh_error = str(err)
            if self.data:
                self._schedule_retry()
                _LOGGER.warning(
                    "Kalenderabgleich für %s fehlgeschlagen; die letzten gültigen %s Termine "
                    "bleiben aktiv, nächster Versuch in %s: %s",
                    self.municipality,
                    len(self.data),
                    RETRY_DELAY,
                    err,
                )
                return self.data
            if cached is not None:
                # Cache aus einem früheren Monat ist besser als gar keine Daten.
                self._schedule_retry()
                _LOGGER.warning(
                    "Kalenderabruf für %s fehlgeschlagen; verwende den Cache vom %s, "
                    "nächster Versuch in %s: %s",
                    self.municipality,
                    cached[1].date().isoformat(),
                    RETRY_DELAY,
                    err,
                )
                events = self._use_cache(cached)
                self.last_diff = CalendarDiff(unchanged=len(events))
                return events
            raise UpdateFailed(
                f"Kalender für {self.municipality} konnte nicht geladen werden: {err}"
            ) from err

        self._cancel_retry()
        # Beim ersten Abruf des Monats dient der (alte) Cache als Vergleichsbasis,
        # damit bestehende Event-UIDs auch über Neustarts hinweg stabil bleiben.
        if self.data is not None:
            previous = self.data
        else:
            previous = cached[0] if cached is not None else []
        reconciled, diff = reconcile_events(previous, downloaded_events)
        self.last_diff = diff
        self.last_refresh_error = None
        self.last_checked = dt_util.now()
        self.source = source
        self.source_notes = notes
        self.from_cache = False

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
        if source == "PDF":
            _LOGGER.warning(
                "Der ICS-Export für %s war nicht verfügbar. Die Termine stammen aus dem "
                "gemeindeweiten PDF-Kalender; Straße und Hausnummer werden dabei nicht "
                "berücksichtigt. Bitte Abholtermine gegenprüfen. %s",
                self.municipality,
                " ".join(notes),
            )

        await self._async_save_cache(reconciled, source, notes)
        return reconciled
