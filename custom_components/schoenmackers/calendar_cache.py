"""Serialisation of cached calendar events (pure, no Home Assistant imports)."""

from __future__ import annotations

from datetime import date, datetime

from .ics_parser import WasteEvent


def _serialize_temporal(value: date | datetime) -> dict[str, str | bool]:
    return {"value": value.isoformat(), "is_datetime": isinstance(value, datetime)}


def _deserialize_temporal(value: dict[str, str | bool]) -> date | datetime:
    raw = str(value["value"])
    if value.get("is_datetime"):
        return datetime.fromisoformat(raw)
    return date.fromisoformat(raw)


def serialize_events(events: list[WasteEvent]) -> list[dict]:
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


def deserialize_events(items: list[dict]) -> list[WasteEvent]:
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


def is_same_month(first: datetime, second: datetime) -> bool:
    """Compare year/month after converting ``first`` into ``second``'s zone."""
    if first.tzinfo is not None and second.tzinfo is not None:
        first = first.astimezone(second.tzinfo)
    return (first.year, first.month) == (second.year, second.month)
