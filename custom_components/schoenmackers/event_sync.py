"""Stable, duplicate-safe reconciliation of calendar downloads."""
from __future__ import annotations
from dataclasses import dataclass, replace
from datetime import date, datetime
from .ics_parser import WasteEvent

@dataclass(frozen=True, slots=True)
class CalendarDiff:
    """Summary of changes between the last and latest downloaded calendar."""
    added: int = 0
    changed: int = 0
    removed: int = 0
    unchanged: int = 0
    @property
    def has_changes(self) -> bool:
        return bool(self.added or self.changed or self.removed)

def _start_identity(value: date | datetime) -> str:
    return value.isoformat()

def _semantic_identity(event: WasteEvent) -> tuple[str, str, str]:
    """Identity independent of provider-generated UIDs where possible."""
    if event.waste_type:
        return ("waste", event.waste_type, _start_identity(event.start))
    if event.uid:
        return ("uid", event.uid, "")
    return ("summary", event.summary.casefold(), _start_identity(event.start))

def _event_content(event: WasteEvent) -> tuple:
    return (event.summary, event.description, event.start, event.end, event.waste_type)

def deduplicate_events(events: list[WasteEvent]) -> list[WasteEvent]:
    """Remove repeated source events while preserving the first stable UID."""
    result: dict[tuple[str, str, str], WasteEvent] = {}
    for event in sorted(events, key=lambda item: item.sort_key):
        key = _semantic_identity(event)
        current = result.get(key)
        if current is None:
            result[key] = event
        elif _event_content(current) != _event_content(event):
            result[key] = replace(
                current,
                summary=max((current.summary, event.summary), key=len),
                description=max((current.description, event.description), key=len),
            )
    return sorted(result.values(), key=lambda item: item.sort_key)

def reconcile_events(previous: list[WasteEvent], incoming: list[WasteEvent]) -> tuple[list[WasteEvent], CalendarDiff]:
    """Reconcile a fresh export with current events without duplicate entries.

    Existing provider UIDs are preferred. If the provider rotates a UID, an
    unchanged waste-type/date match keeps the previous UID for calendar clients.
    """
    previous = deduplicate_events(previous)
    old_by_uid = {event.uid: event for event in previous if event.uid}
    old_by_semantic = {_semantic_identity(event): event for event in previous}
    matched_old_uids: set[str] = set()
    result: list[WasteEvent] = []
    added = changed = unchanged = 0

    for fresh in deduplicate_events(incoming):
        old = old_by_uid.get(fresh.uid) if fresh.uid else None
        if old is not None and old.uid in matched_old_uids:
            old = None
        if old is None:
            candidate = old_by_semantic.get(_semantic_identity(fresh))
            if candidate is not None and candidate.uid not in matched_old_uids:
                old = candidate
        if old is None:
            result.append(fresh)
            added += 1
            continue
        matched_old_uids.add(old.uid)
        reconciled = replace(fresh, uid=old.uid)
        if _event_content(reconciled) == _event_content(old):
            result.append(old)
            unchanged += 1
        else:
            result.append(reconciled)
            changed += 1

    removed = sum(1 for event in previous if event.uid and event.uid not in matched_old_uids)
    result.sort(key=lambda item: item.sort_key)
    return result, CalendarDiff(added=added, changed=changed, removed=removed, unchanged=unchanged)
