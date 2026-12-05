"""Standalone smoke test for the dependency-free ICS parser."""
from datetime import timezone
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
root_pkg = types.ModuleType("custom_components")
root_pkg.__path__ = [str(ROOT / "custom_components")]
pkg = types.ModuleType("custom_components.schoenmackers")
pkg.__path__ = [str(ROOT / "custom_components" / "schoenmackers")]
sys.modules.setdefault("custom_components", root_pkg)
sys.modules["custom_components.schoenmackers"] = pkg

from custom_components.schoenmackers.ics_parser import parse_ics  # noqa: E402

sample = Path(__file__).with_name("sample.ics").read_text(encoding="utf-8")
events = parse_ics(sample, timezone.utc)
assert len(events) == 3, events
assert [event.waste_type for event in events] == ["restmuell", "bio", "papier"]
assert events[0].start.isoformat() == "2027-01-05"
assert events[1].start.isoformat() == "2027-01-12T06:00:00+01:00"
print(f"OK: {len(events)} ICS events parsed and classified")
