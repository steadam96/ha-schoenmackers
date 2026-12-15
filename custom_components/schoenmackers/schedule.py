"""Group collection events by day (pure helpers, no Home Assistant imports)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, tzinfo

from .const import UNKNOWN_WASTE, UNKNOWN_WASTE_KEY, WASTE_TYPES
from .ics_parser import WasteEvent

_ORDER = {key: index for index, key in enumerate(WASTE_TYPES)}


def event_date(value: date | datetime, tz: tzinfo | None = None) -> date:
    """Return the calendar day of an event in the given (local) time zone."""
    if isinstance(value, datetime):
        if tz is not None and value.tzinfo is not None:
            return value.astimezone(tz).date()
        return value.date()
    return value


@dataclass(frozen=True, slots=True)
class PickupItem:
    """One waste fraction collected on a day."""

    key: str
    name: str
    icon: str
    color: str

    def as_dict(self) -> dict[str, str]:
        return {"key": self.key, "name": self.name, "icon": self.icon, "color": self.color}


@dataclass(frozen=True, slots=True)
class PickupDay:
    """All fractions collected on one calendar day."""

    day: date
    items: tuple[PickupItem, ...]

    @property
    def names(self) -> list[str]:
        return [item.name for item in self.items]

    @property
    def keys(self) -> list[str]:
        return [item.key for item in self.items]


def item_for_event(event: WasteEvent) -> PickupItem:
    """Describe an event; unrecognised fractions keep their original title."""
    definition = WASTE_TYPES.get(event.waste_type) if event.waste_type else None
    if definition is not None:
        return PickupItem(
            event.waste_type, definition["name"], definition["icon"], definition["color"]
        )
    return PickupItem(
        UNKNOWN_WASTE_KEY,
        event.summary or UNKNOWN_WASTE["name"],
        UNKNOWN_WASTE["icon"],
        UNKNOWN_WASTE["color"],
    )


def build_pickup_days(
    events: Iterable[WasteEvent],
    start: date,
    tz: tzinfo | None = None,
    limit: int | None = None,
) -> list[PickupDay]:
    """Group events from ``start`` onwards into sorted pickup days."""
    grouped: dict[date, dict[tuple[str, str], PickupItem]] = {}
    for event in events:
        day = event_date(event.start, tz)
        if day < start:
            continue
        item = item_for_event(event)
        grouped.setdefault(day, {})[(item.key, item.name)] = item

    days: list[PickupDay] = []
    for day in sorted(grouped):
        items = sorted(
            grouped[day].values(),
            key=lambda item: (_ORDER.get(item.key, len(_ORDER)), item.name.casefold()),
        )
        days.append(PickupDay(day, tuple(items)))
        if limit is not None and len(days) >= limit:
            break
    return days


def items_on(days: Iterable[PickupDay], target: date) -> tuple[PickupItem, ...]:
    """Return the items collected on ``target`` (empty if none)."""
    for pickup_day in days:
        if pickup_day.day == target:
            return pickup_day.items
    return ()


def filter_items(
    items: Iterable[PickupItem], waste_types: frozenset[str] | None
) -> tuple[PickupItem, ...]:
    """Keep only the selected fractions (``None`` keeps all)."""
    if waste_types is None:
        return tuple(items)
    return tuple(item for item in items if item.key in waste_types)


def join_names(names: list[str]) -> str:
    """German enumeration: 'A', 'A und B', 'A, B und C'."""
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " und " + names[-1]
