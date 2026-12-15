"""Small dependency-free iCalendar parser for Schönmackers collection events.

This deliberately supports the common VEVENT date/time forms used by municipal
calendar exports. Unknown properties are ignored. Recurrence rules are not
expanded; the provider is expected to export explicit collection dates.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo
import re
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .const import WASTE_TYPES


@dataclass(frozen=True, slots=True)
class WasteEvent:
    """One collection event parsed from an ICS file."""

    uid: str
    summary: str
    description: str
    start: date | datetime
    end: date | datetime
    waste_type: str | None

    @property
    def sort_key(self) -> float:
        if isinstance(self.start, datetime):
            value = self.start
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            return value.timestamp()
        return datetime.combine(self.start, time.min, tzinfo=timezone.utc).timestamp()


def _unescape(value: str) -> str:
    return (
        value.replace(r"\n", "\n")
        .replace(r"\N", "\n")
        .replace(r"\,", ",")
        .replace(r"\;", ";")
        .replace(r"\\", "\\")
    )


def _unfold_lines(content: str) -> list[str]:
    lines: list[str] = []
    for raw_line in content.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw_line.startswith((" ", "\t")) and lines:
            lines[-1] += raw_line[1:]
        else:
            lines.append(raw_line)
    return lines


def _parse_property(line: str) -> tuple[str, dict[str, str], str] | None:
    if ":" not in line:
        return None
    left, value = line.split(":", 1)
    chunks = left.split(";")
    name = chunks[0].upper()
    params: dict[str, str] = {}
    for chunk in chunks[1:]:
        if "=" in chunk:
            key, parameter = chunk.split("=", 1)
            params[key.upper()] = parameter.strip('"')
    return name, params, value


def _parse_date_value(value: str, params: dict[str, str], default_tz: tzinfo) -> date | datetime:
    value_type = params.get("VALUE", "").upper()
    if value_type == "DATE" or re.fullmatch(r"\d{8}", value):
        return datetime.strptime(value[:8], "%Y%m%d").date()

    if value.endswith("Z"):
        parsed = datetime.strptime(value, "%Y%m%dT%H%M%SZ")
        return parsed.replace(tzinfo=ZoneInfo("UTC"))

    parsed = datetime.strptime(value, "%Y%m%dT%H%M%S")
    tzid = params.get("TZID")
    if tzid:
        try:
            return parsed.replace(tzinfo=ZoneInfo(tzid))
        except ZoneInfoNotFoundError:
            pass
    return parsed.replace(tzinfo=default_tz)


def _match_waste_type(text: str) -> str | None:
    normalized = text.casefold()
    for key, definition in WASTE_TYPES.items():
        if any(pattern.casefold() in normalized for pattern in definition["patterns"]):
            return key
    return None


def classify_waste_type(summary: str, description: str = "") -> str | None:
    """Classify an ICS event: the title decides, the description is only a fallback.

    Descriptions can mention other fractions ("kein Restabfall einwerfen"), so
    matching title and description together could pick the wrong fraction.
    """
    return _match_waste_type(summary) or _match_waste_type(description)


def parse_ics(content: str, default_tz: tzinfo) -> list[WasteEvent]:
    """Parse VCALENDAR content into sorted collection events."""
    events: list[WasteEvent] = []
    current: dict[str, Any] | None = None

    for line in _unfold_lines(content.lstrip("\ufeff")):
        prop = _parse_property(line)
        if prop is None:
            continue
        name, params, value = prop
        if name == "BEGIN" and value.upper() == "VEVENT":
            current = {}
            continue
        if name == "END" and value.upper() == "VEVENT":
            if current is None:
                continue
            summary = _unescape(str(current.get("SUMMARY", "Abholung"))).strip()
            description = _unescape(str(current.get("DESCRIPTION", ""))).strip()
            categories = _unescape(str(current.get("CATEGORIES", ""))).strip()
            start = current.get("DTSTART")
            if start is None:
                current = None
                continue
            end = current.get("DTEND")
            if end is None:
                end = start + timedelta(days=1) if isinstance(start, date) and not isinstance(start, datetime) else start + timedelta(hours=1)
            if isinstance(start, date) and not isinstance(start, datetime):
                if isinstance(end, datetime):
                    end = end.date()
                if end <= start:
                    end = start + timedelta(days=1)
            events.append(
                WasteEvent(
                    uid=str(current.get("UID", f"{start.isoformat()}-{summary}")),
                    summary=summary,
                    description=description,
                    start=start,
                    end=end,
                    waste_type=classify_waste_type(summary, f"{description} {categories}"),
                )
            )
            current = None
            continue
        if current is None:
            continue
        if name in {"DTSTART", "DTEND"}:
            current[name] = _parse_date_value(value, params, default_tz)
        elif name in {"SUMMARY", "DESCRIPTION", "CATEGORIES", "UID"}:
            current[name] = value

    events.sort(key=lambda event: event.sort_key)
    return events
