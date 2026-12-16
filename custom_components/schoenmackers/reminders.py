"""Reminder settings and message logic (pure, no Home Assistant imports)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from .const import (
    CONF_NOTIFY_ENTITIES,
    CONF_NOTIFY_PERSISTENT,
    CONF_NOTIFY_SERVICES,
    CONF_REMINDER_DAY_ENABLED,
    CONF_REMINDER_DAY_TIME,
    CONF_REMINDER_EVE_ENABLED,
    CONF_REMINDER_EVE_TIME,
    CONF_REMINDER_WASTE_TYPES,
    DEFAULT_DAY_TIME,
    DEFAULT_EVE_TIME,
    CONF_ROTATION_ENABLED,
    CONF_ROTATION_PARTY_COUNT,
    CONF_ROTATION_MY_PARTY,
    CONF_ROTATION_START_PARTY,
    CONF_ROTATION_MODE,
    CONF_ROTATION_START_DATE,
    CONF_ROTATION_WEEKDAY,
)
from .schedule import PickupItem, join_names

CATCH_UP_GRACE = timedelta(hours=2)
_SENT_RETENTION_DAYS = 7


@dataclass(frozen=True, slots=True)
class Reminder:
    """One reminder: ``days_before`` days ahead of the pickup, at ``at``."""

    key: str
    days_before: int
    at: time


@dataclass(frozen=True, slots=True)
class ReminderSettings:
    reminders: tuple[Reminder, ...]
    waste_types: frozenset[str] | None
    notify_services: tuple[str, ...]
    notify_entities: tuple[str, ...]
    persistent: bool

    @property
    def has_targets(self) -> bool:
        return bool(self.notify_services or self.notify_entities or self.persistent)


def parse_time(value: object, default: str) -> time:
    """Parse 'HH:MM[:SS]' from the time selector, falling back to the default."""
    for candidate in (value, default):
        if isinstance(candidate, time):
            return candidate.replace(microsecond=0, tzinfo=None)
        if isinstance(candidate, str):
            try:
                return time.fromisoformat(candidate).replace(microsecond=0, tzinfo=None)
            except ValueError:
                continue
    return time(18, 0)


def parse_settings(options: Mapping[str, object]) -> ReminderSettings:
    """Build settings from config entry options (missing keys = disabled)."""
    reminders: list[Reminder] = []
    if options.get(CONF_REMINDER_EVE_ENABLED):
        reminders.append(
            Reminder("eve", 1, parse_time(options.get(CONF_REMINDER_EVE_TIME), DEFAULT_EVE_TIME))
        )
    if options.get(CONF_REMINDER_DAY_ENABLED):
        reminders.append(
            Reminder("day", 0, parse_time(options.get(CONF_REMINDER_DAY_TIME), DEFAULT_DAY_TIME))
        )

    selected = options.get(CONF_REMINDER_WASTE_TYPES)
    waste_types = frozenset(str(item) for item in selected) if selected else None

    return ReminderSettings(
        reminders=tuple(reminders),
        waste_types=waste_types,
        notify_services=tuple(str(item) for item in options.get(CONF_NOTIFY_SERVICES) or ()),
        notify_entities=tuple(str(item) for item in options.get(CONF_NOTIFY_ENTITIES) or ()),
        persistent=bool(options.get(CONF_NOTIFY_PERSISTENT)),
    )


def target_date(today: date, reminder: Reminder) -> date:
    """The pickup day a reminder fired ``today`` is about."""
    return today + timedelta(days=reminder.days_before)


def sent_key(reminder: Reminder, pickup_day: date) -> str:
    return f"{reminder.key}:{pickup_day.isoformat()}"


def prune_sent(sent: Mapping[str, str], today: date) -> dict[str, str]:
    """Drop bookkeeping entries for pickup days that are long past."""
    limit = today - timedelta(days=_SENT_RETENTION_DAYS)
    kept: dict[str, str] = {}
    for key, value in sent.items():
        try:
            pickup_day = date.fromisoformat(key.split(":", 1)[1])
        except (IndexError, ValueError):
            continue
        if pickup_day >= limit:
            kept[key] = value
    return kept


def prune_delivery_progress(
    progress: Mapping[str, set[str]], today: date
) -> dict[str, set[str]]:
    """Drop partial-delivery records for pickup days that are long past."""
    limit = today - timedelta(days=_SENT_RETENTION_DAYS)
    kept: dict[str, object] = {}
    for key, value in progress.items():
        try:
            pickup_day = date.fromisoformat(key.split(":", 1)[1])
        except (IndexError, ValueError):
            continue
        if pickup_day >= limit:
            kept[key] = value
    return kept


def catch_up_due(now: datetime, at: time, grace: timedelta = CATCH_UP_GRACE) -> bool:
    """True if the reminder time passed today, but only just (restart case)."""
    scheduled = now.replace(
        hour=at.hour, minute=at.minute, second=at.second, microsecond=0
    )
    return scheduled < now <= scheduled + grace


def relative_day_word(days: int) -> str:
    if days == 0:
        return "heute"
    if days == 1:
        return "morgen"
    if days == 2:
        return "übermorgen"
    return f"in {days} Tagen"


def build_message(
    days_ahead: int, items: tuple[PickupItem, ...] | list[PickupItem], test: bool = False
) -> tuple[str, str]:
    """Return (title, message) for a reminder."""
    word = relative_day_word(days_ahead)
    names = join_names([item.name for item in items])
    title = f"Müllabfuhr {word}"
    message = f"{word[0].upper()}{word[1:]} wird abgeholt: {names}."
    if test:
        title = f"Test – {title}"
    return title, message


def _rotation_cycle_start(
    start_date: date, mode: str, cycle: int, first_weekday: date | None = None
) -> date:
    """Return the first date of a rotation cycle."""
    if cycle <= 0:
        return start_date
    if mode == "weekly":
        assert first_weekday is not None
        return first_weekday + timedelta(days=(cycle - 1) * 7)

    month_index = start_date.year * 12 + start_date.month - 1 + cycle
    return date(month_index // 12, month_index % 12 + 1, 1)


def rotation_status(options: Mapping[str, object], today: date) -> dict[str, object]:
    """Describe the active party and the next dates in the configured rotation.

    The same cycle calculation is used by the reminder gate and the status sensor
    so the visible status can never disagree with reminder eligibility.
    """
    if not options.get(CONF_ROTATION_ENABLED):
        return {"enabled": False, "valid": True, "is_my_turn": True}

    try:
        party_count = int(options.get(CONF_ROTATION_PARTY_COUNT, 3))
        my_party = int(options.get(CONF_ROTATION_MY_PARTY, 1))
        start_party = int(options.get(CONF_ROTATION_START_PARTY, 1))
    except (TypeError, ValueError):
        return {"enabled": True, "valid": False, "is_my_turn": True}
    if (
        party_count < 2
        or not (1 <= my_party <= party_count)
        or not (1 <= start_party <= party_count)
    ):
        return {"enabled": True, "valid": False, "is_my_turn": True}

    raw_start = options.get(CONF_ROTATION_START_DATE)
    try:
        if isinstance(raw_start, datetime):
            start_date = raw_start.date()
        elif isinstance(raw_start, date):
            start_date = raw_start
        else:
            start_date = date.fromisoformat(str(raw_start))
    except (TypeError, ValueError):
        return {"enabled": True, "valid": False, "is_my_turn": True}

    mode = str(options.get(CONF_ROTATION_MODE, "monthly"))
    if mode not in {"monthly", "weekly"}:
        mode = "monthly"

    first_weekday = None
    weekday = None
    if mode == "weekly":
        try:
            weekday = int(options.get(CONF_ROTATION_WEEKDAY, start_date.weekday()))
        except (TypeError, ValueError):
            weekday = start_date.weekday()
        if not 0 <= weekday <= 6:
            weekday = start_date.weekday()
        # The start party owns the start date. The first handover is the first
        # selected weekday strictly after that date; matching weekdays mean
        # the first handover is one week later.
        days_until_weekday = (weekday - start_date.weekday()) % 7
        if days_until_weekday == 0:
            days_until_weekday = 7
        first_weekday = start_date + timedelta(days=days_until_weekday)

    result: dict[str, object] = {
        "enabled": True,
        "valid": True,
        "mode": mode,
        "party_count": party_count,
        "my_party": my_party,
        "start_party": start_party,
        "start_date": start_date,
        "weekday": weekday,
    }

    if today < start_date:
        target_cycle = (my_party - start_party) % party_count
        result.update(
            {
                "active_party": None,
                "is_my_turn": False,
                "next_change": start_date,
                "my_turn_since": None,
                "next_my_turn": _rotation_cycle_start(
                    start_date, mode, target_cycle, first_weekday
                ),
            }
        )
        return result

    if mode == "weekly":
        assert first_weekday is not None
        cycle = (
            0
            if today < first_weekday
            else 1 + (today - first_weekday).days // 7
        )
    else:
        cycle = (
            (today.year - start_date.year) * 12
            + today.month
            - start_date.month
        )

    active_party = ((start_party - 1 + cycle) % party_count) + 1
    is_my_turn = active_party == my_party
    cycle_start = _rotation_cycle_start(start_date, mode, cycle, first_weekday)
    next_my_cycle = cycle + ((my_party - active_party) % party_count)
    if is_my_turn:
        # "next_my_turn" means the next future turn, not the current one.
        next_my_cycle += party_count

    result.update(
        {
            "active_party": active_party,
            "is_my_turn": is_my_turn,
            "next_change": _rotation_cycle_start(
                start_date, mode, cycle + 1, first_weekday
            ),
            "my_turn_since": cycle_start if is_my_turn else None,
            "next_my_turn": _rotation_cycle_start(
                start_date, mode, next_my_cycle, first_weekday
            ),
        }
    )
    return result


def rotation_is_my_turn(options: Mapping[str, object], pickup_day: date) -> bool:
    """Return whether this pickup date belongs to the configured household party."""
    return bool(rotation_status(options, pickup_day).get("is_my_turn", True))
