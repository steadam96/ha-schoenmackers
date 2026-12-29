"""Send pickup reminders (evening before and/or morning of the pickup day)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_REMINDER
from .reminders import (
    CATCH_UP_GRACE,
    Reminder,
    ReminderSettings,
    build_message,
    catch_up_due,
    parse_settings,
    prune_delivery_progress,
    prune_sent,
    sent_key,
    target_date,
    rotation_is_my_turn,
)
from .schedule import (
    PickupItem,
    build_pickup_days,
    filter_items,
    items_on,
)

if TYPE_CHECKING:
    from .coordinator import SchoenmackersCoordinator

_LOGGER = logging.getLogger(__name__)
_STORAGE_VERSION = 1
_RETRY_INTERVAL = timedelta(minutes=5)


class ReminderManager:
    """Schedules reminders from the config entry options."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, coordinator: SchoenmackersCoordinator
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = coordinator
        self.settings: ReminderSettings = parse_settings(entry.options)
        self._store: Store[dict] = Store(
            hass, _STORAGE_VERSION, f"{DOMAIN}_{entry.entry_id}_reminders"
        )
        self._sent: dict[str, str] = {}
        # Per-destination progress prevents a retry from duplicating messages that
        # were already delivered to other configured destinations.
        self._delivered: dict[str, set[str]] = {}
        self._unsubs: list = []
        self._retry_unsubs: dict[str, object] = {}
        self._in_flight: set[str] = set()

    # --------------------------------------------------------------- lifecycle

    async def async_start(self) -> None:
        """Load bookkeeping and schedule the configured reminders."""
        try:
            stored = await self._store.async_load() or {}
            self._sent = dict(stored.get("sent", {}))
            self._delivered = {
                str(key): set(value)
                for key, value in (stored.get("delivered", {}) or {}).items()
                if isinstance(value, (list, tuple, set))
            }
        except Exception as err:  # noqa: BLE001 - bookkeeping must never block setup
            _LOGGER.warning("Erinnerungsprotokoll konnte nicht gelesen werden: %s", err)
            self._sent = {}
            self._delivered = {}

        for reminder in self.settings.reminders:
            self._unsubs.append(
                async_track_time_change(
                    self.hass,
                    self._make_callback(reminder),
                    hour=reminder.at.hour,
                    minute=reminder.at.minute,
                    second=reminder.at.second,
                )
            )
            _LOGGER.debug(
                "Erinnerung '%s' für %s geplant: täglich %s Uhr",
                reminder.key,
                self.coordinator.municipality,
                reminder.at.isoformat(),
            )

        # Nur nach einem Home-Assistant-Neustart nachholen, nicht nach dem Speichern
        # der Optionen (das lädt die Integration ebenfalls neu).
        if self.settings.reminders and self.hass.state is not CoreState.running:
            unsub = async_at_started(self.hass, self._async_started)
            if unsub is not None:
                self._unsubs.append(unsub)

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        for unsub in self._retry_unsubs.values():
            unsub()
        self._retry_unsubs.clear()

    @callback
    def _async_started(self, hass: HomeAssistant) -> None:
        self.entry.async_create_background_task(
            self.hass, self._async_catch_up(), f"{DOMAIN} reminder catch-up"
        )

    async def _async_catch_up(self) -> None:
        """Send a reminder that fell into a restart gap (within the grace period)."""
        now = dt_util.now()
        for reminder in self.settings.reminders:
            if catch_up_due(now, reminder.at):
                await self._async_fire(reminder, now.date())

    def _make_callback(self, reminder: Reminder):
        async def _fire(now: datetime) -> None:
            await self._async_fire(reminder, now.date())

        return _fire

    # ----------------------------------------------------------------- sending

    def _delivery_routes(self, *, test: bool = False) -> list[str]:
        """Return stable IDs for all configured delivery destinations."""
        routes = [f"service:{service}" for service in self.settings.notify_services]
        if self.settings.notify_entities:
            entities = ",".join(sorted(self.settings.notify_entities))
            routes.append(f"entities:{entities}")
        if self.settings.persistent or (test and not self.settings.has_targets):
            routes.append("persistent_notification")
        return routes

    async def _async_save_bookkeeping(self) -> None:
        """Persist completed reminders and partial delivery progress."""
        try:
            await self._store.async_save(
                {
                    "sent": self._sent,
                    "delivered": {
                        key: sorted(routes) for key, routes in self._delivered.items()
                    },
                }
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Erinnerungsprotokoll konnte nicht gespeichert werden: %s", err)

    async def _async_fire(
        self, reminder: Reminder, today: date, retry_until: datetime | None = None
    ) -> bool:
        """Send once per pickup day; failed destinations are retried independently."""
        pickup_day = target_date(today, reminder)
        # Evaluate against the pickup date so retries and catch-up use the same party.
        if not rotation_is_my_turn(self.entry.options, pickup_day):
            return False
        key = sent_key(reminder, pickup_day)
        if key in self._sent or key in self._in_flight:
            return False

        days = build_pickup_days(
            self.coordinator.data or [], pickup_day, dt_util.get_default_time_zone(), limit=1
        )
        items = filter_items(items_on(days, pickup_day), self.settings.waste_types)
        if not items:
            return False

        self._in_flight.add(key)
        try:
            routes = self._delivery_routes()
            completed = self._delivered.setdefault(key, set())
            title, message = build_message(reminder.days_before, items)
            await self._async_deliver(
                title,
                message,
                reminder.key,
                pickup_day,
                items,
                test=False,
                completed=completed,
                progress_key=key,
            )

            # If no notify destination was configured, the documented HA event is
            # still a valid delivery path for users who build their own automation.
            if routes and not all(route in completed for route in routes):
                self._schedule_retry(reminder, today, key, retry_until)
                return False

            self._sent[key] = dt_util.now().isoformat()
            self._delivered.pop(key, None)
            self._sent = prune_sent(self._sent, today)
            self._delivered = prune_delivery_progress(self._delivered, today)
            await self._async_save_bookkeeping()
            self._fire_event(reminder.key, pickup_day, items, title, message, test=False)
            return True
        finally:
            self._in_flight.discard(key)

    def _schedule_retry(
        self,
        reminder: Reminder,
        today: date,
        key: str,
        retry_until: datetime | None,
    ) -> None:
        """Retry failed destinations every five minutes for up to two hours."""
        if key in self._retry_unsubs:
            return
        if retry_until is None:
            scheduled = datetime.combine(
                today, reminder.at, tzinfo=dt_util.get_default_time_zone()
            )
            retry_until = scheduled + CATCH_UP_GRACE
        remaining = retry_until - dt_util.now()
        if remaining <= timedelta(0):
            _LOGGER.warning(
                "Erinnerung '%s' für %s konnte innerhalb des Zeitfensters nicht vollständig zugestellt werden",
                reminder.key,
                today,
            )
            return
        delay = min(_RETRY_INTERVAL, remaining)

        @callback
        def _retry(_now: datetime) -> None:
            self._retry_unsubs.pop(key, None)
            self.entry.async_create_background_task(
                self.hass,
                self._async_fire(reminder, today, retry_until),
                f"{DOMAIN} reminder retry",
            )

        unsub = async_call_later(self.hass, delay, _retry)
        if unsub is not None:
            self._retry_unsubs[key] = unsub

    async def async_send_test(self) -> None:
        """Send a message for the next pickup day to all configured targets."""
        today = dt_util.now().date()
        days = build_pickup_days(
            self.coordinator.data or [], today, dt_util.get_default_time_zone(), limit=1
        )
        if not days:
            title = "Test – Müllabfuhr"
            message = "Es sind keine kommenden Abholtermine vorhanden."
            await self._async_deliver(
                title, message, "test", today, (), test=True, completed=set()
            )
            self._fire_event("test", today, (), title, message, test=True)
            return
        first = days[0]
        title, message = build_message((first.day - today).days, first.items, test=True)
        await self._async_deliver(
            title, message, "test", first.day, first.items, test=True, completed=set()
        )
        self._fire_event("test", first.day, first.items, title, message, test=True)

    async def _async_deliver(
        self,
        title: str,
        message: str,
        reminder_key: str,
        pickup_day: date,
        items: tuple[PickupItem, ...],
        *,
        test: bool,
        completed: set[str],
        progress_key: str | None = None,
    ) -> None:
        """Attempt every destination not yet confirmed as delivered."""
        _LOGGER.info("Schönmackers-Erinnerung (%s): %s", self.coordinator.municipality, message)

        for service in self.settings.notify_services:
            route = f"service:{service}"
            if route in completed:
                continue
            try:
                await self.hass.services.async_call(
                    "notify",
                    service,
                    {"title": title, "message": message},
                    blocking=True,
                )
            except Exception as err:  # noqa: BLE001 - one broken target must not stop the others
                _LOGGER.warning("Benachrichtigung über notify.%s fehlgeschlagen: %s", service, err)
            else:
                completed.add(route)
                if progress_key is not None:
                    self._delivered[progress_key] = set(completed)
                    await self._async_save_bookkeeping()

        if self.settings.notify_entities:
            route = f"entities:{','.join(sorted(self.settings.notify_entities))}"
            if route not in completed:
                try:
                    await self.hass.services.async_call(
                        "notify",
                        "send_message",
                        {"title": title, "message": message},
                        target={"entity_id": list(self.settings.notify_entities)},
                        blocking=True,
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.warning("Benachrichtigung über notify-Entitäten fehlgeschlagen: %s", err)
                else:
                    completed.add(route)
                    if progress_key is not None:
                        self._delivered[progress_key] = set(completed)
                        await self._async_save_bookkeeping()

        if self.settings.persistent or (test and not self.settings.has_targets):
            route = "persistent_notification"
            if route not in completed:
                try:
                    await self.hass.services.async_call(
                        "persistent_notification",
                        "create",
                        {
                            "title": title,
                            "message": message,
                            "notification_id": f"{DOMAIN}_{self.entry.entry_id}_{reminder_key}",
                        },
                        blocking=True,
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.warning("Persistente Benachrichtigung fehlgeschlagen: %s", err)
                else:
                    completed.add(route)
                    if progress_key is not None:
                        self._delivered[progress_key] = set(completed)
                        await self._async_save_bookkeeping()

    def _fire_event(
        self,
        reminder_key: str,
        pickup_day: date,
        items: tuple[PickupItem, ...],
        title: str,
        message: str,
        *,
        test: bool,
    ) -> None:
        """Fire the integration event after delivery has completed."""
        self.hass.bus.async_fire(
            EVENT_REMINDER,
            {
                "entry_id": self.entry.entry_id,
                "municipality": self.coordinator.municipality,
                "address": self.coordinator.address,
                "reminder": reminder_key,
                "test": test,
                "date": pickup_day.isoformat(),
                "waste_keys": [item.key for item in items],
                "waste_names": [item.name for item in items],
                "title": title,
                "message": message,
            },
        )
