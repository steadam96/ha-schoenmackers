"""Tests for day grouping and reminder message logic."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from _pkg import load_package

load_package()

from custom_components.schoenmackers.ics_parser import WasteEvent  # noqa: E402
from custom_components.schoenmackers.reminders import (  # noqa: E402
    Reminder, build_message, catch_up_due, parse_settings, prune_delivery_progress, prune_sent, sent_key, target_date,
)
from custom_components.schoenmackers.schedule import (  # noqa: E402
    build_pickup_days, event_date, filter_items, items_on, join_names,
)


def ev(day, summary, waste_type, uid=None):
    return WasteEvent(uid or f"{summary}-{day}", summary, "", day, day + timedelta(days=1), waste_type)


d = date(2027, 1, 5)
events = [
    ev(d, "Papierabfall", "papier"),
    ev(d, "Restabfall", "restmuell"),
    ev(d, "Restabfall", "restmuell", uid="dup"),            # Duplikat am selben Tag
    ev(d + timedelta(days=7), "Bioabfall", "bio"),
    ev(d + timedelta(days=9), "Windeltonne", None),          # unbekannte Art
    ev(d - timedelta(days=3), "Bioabfall", "bio"),           # Vergangenheit
]

days = build_pickup_days(events, d)
assert [p.day for p in days] == [d, d + timedelta(days=7), d + timedelta(days=9)], days
assert days[0].keys == ["restmuell", "papier"], days[0].keys      # feste Reihenfolge, Duplikat entfernt
assert days[2].names == ["Windeltonne"] and days[2].keys == ["sonstige"]
assert len(build_pickup_days(events, d, limit=2)) == 2
assert items_on(days, d + timedelta(days=1)) == ()
assert [i.key for i in filter_items(days[0].items, frozenset({"papier"}))] == ["papier"]
assert len(filter_items(days[0].items, None)) == 2

# Zeitzone: 23:30 UTC am 4.1. ist in Berlin schon der 5.1.
utc_late = datetime(2027, 1, 4, 23, 30, tzinfo=timezone.utc)
assert event_date(utc_late) == date(2027, 1, 4)
assert event_date(utc_late, ZoneInfo("Europe/Berlin")) == date(2027, 1, 5)

assert join_names(["A"]) == "A"
assert join_names(["A", "B"]) == "A und B"
assert join_names(["A", "B", "C"]) == "A, B und C"

# Nachrichten
title, msg = build_message(1, days[0].items)
assert (title, msg) == ("Müllabfuhr morgen", "Morgen wird abgeholt: Restmüll und Papier."), (title, msg)
assert build_message(0, days[0].items)[1].startswith("Heute wird abgeholt")
assert build_message(3, days[1].items)[1] == "In 3 Tagen wird abgeholt: Bioabfall."
assert build_message(1, days[0].items, test=True)[0] == "Test – Müllabfuhr morgen"

# Einstellungen
assert parse_settings({}).reminders == ()
s = parse_settings({
    "reminder_eve_enabled": True, "reminder_eve_time": "19:30:00",
    "reminder_day_enabled": True, "reminder_day_time": "06:45",
    "reminder_waste_types": ["bio"], "notify_services": ["mobile_app_x"],
})
assert s.reminders == (Reminder("eve", 1, time(19, 30)), Reminder("day", 0, time(6, 45)))
assert s.waste_types == frozenset({"bio"}) and s.has_targets
assert parse_settings({"reminder_eve_enabled": True, "reminder_eve_time": "kaputt"}).reminders[0].at == time(18, 0)
assert parse_settings({"reminder_day_enabled": True}).reminders[0].at == time(7, 0)
assert parse_settings({"reminder_waste_types": []}).waste_types is None      # leer = alle
assert not parse_settings({}).has_targets

# Zieltag und Protokoll
eve = Reminder("eve", 1, time(18, 0))
assert target_date(date(2027, 1, 4), eve) == date(2027, 1, 5)
assert sent_key(eve, d) == "eve:2027-01-05"
kept = prune_sent({"eve:2027-01-05": "x", "day:2026-12-01": "y", "kaputt": "z"}, date(2027, 1, 6))
progress = prune_delivery_progress(
    {"eve:2027-01-05": {"service:x"}, "day:2026-12-01": {"service:y"}, "kaputt": {"x"}},
    date(2027, 1, 6),
)
assert progress == {"eve:2027-01-05": {"service:x"}}
assert kept == {"eve:2027-01-05": "x"}, kept

# Nachholen nur kurz nach der Zeit
at = time(18, 0)
tz = ZoneInfo("Europe/Berlin")
assert catch_up_due(datetime(2027, 1, 4, 18, 30, tzinfo=tz), at)
assert not catch_up_due(datetime(2027, 1, 4, 17, 59, tzinfo=tz), at)
assert not catch_up_due(datetime(2027, 1, 4, 21, 0, tzinfo=tz), at)
print("OK: schedule grouping, reminder settings/messages, catch-up window")
