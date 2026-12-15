"""Cache serialisation round trip and month comparison."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from _pkg import load_package

load_package()

from custom_components.schoenmackers.calendar_cache import (  # noqa: E402
    deserialize_events, is_same_month, serialize_events,
)
from custom_components.schoenmackers.ics_parser import WasteEvent  # noqa: E402

tz = ZoneInfo("Europe/Berlin")
events = [
    WasteEvent("a", "Restabfall", "x", date(2027, 1, 5), date(2027, 1, 6), "restmuell"),
    WasteEvent("b", "Bio", "", datetime(2027, 1, 12, 6, tzinfo=tz), datetime(2027, 1, 12, 7, tzinfo=tz), None),
]
assert deserialize_events(serialize_events(events)) == events

# 31.12. 23:30 in Berlin ist 22:30 UTC: gleicher Monat nur in der richtigen Zone
last = datetime(2026, 12, 31, 22, 30, tzinfo=timezone.utc)
assert not is_same_month(last, datetime(2027, 1, 1, 12, tzinfo=tz))
assert is_same_month(last, datetime(2026, 12, 31, 12, tzinfo=tz))
print("OK: cache round trip and month comparison")
