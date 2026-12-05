"""Tests for duplicate-safe calendar reconciliation."""
from datetime import date, timedelta
from pathlib import Path
import sys, types
ROOT = Path(__file__).resolve().parents[1]
root_pkg = types.ModuleType("custom_components"); root_pkg.__path__ = [str(ROOT / "custom_components")]
sys.modules.setdefault("custom_components", root_pkg)
pkg = types.ModuleType("custom_components.schoenmackers"); pkg.__path__ = [str(ROOT / "custom_components" / "schoenmackers")]
sys.modules["custom_components.schoenmackers"] = pkg
from custom_components.schoenmackers.ics_parser import WasteEvent
from custom_components.schoenmackers.event_sync import deduplicate_events, reconcile_events

def event(uid, day, summary="Restabfall", description="Restabfall nicht vergessen!", waste_type="restmuell"):
    pickup = date(2027, 1, day)
    return WasteEvent(uid, summary, description, pickup, pickup + timedelta(days=1), waste_type)

assert len(deduplicate_events([event("uid-a", 5), event("uid-b", 5)])) == 1
same, diff = reconcile_events([event("original", 5)], [event("rotated", 5)])
assert len(same) == 1 and same[0].uid == "original"
assert (diff.added, diff.changed, diff.removed, diff.unchanged) == (0, 0, 0, 1)
moved, diff = reconcile_events([event("stable", 5)], [event("stable", 6)])
assert len(moved) == 1 and moved[0].start == date(2027, 1, 6)
assert (diff.added, diff.changed, diff.removed) == (0, 1, 0)
new, diff = reconcile_events([event("keep", 5), event("remove", 7)], [event("keep-new", 5), event("new", 9)])
assert len(new) == 2 and (diff.unchanged, diff.added, diff.removed) == (1, 1, 1)
print("OK: de-duplication, stable UIDs, changes, additions and removals")
