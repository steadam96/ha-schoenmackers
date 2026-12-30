"""ReminderManager with stubbed Home Assistant: scheduling, dedupe, filters, catch-up, test."""
import asyncio
from datetime import date, datetime, time, timedelta
import sys
import types

from _pkg import load_package
import ha_stubs

world = ha_stubs.install()
load_package()

from custom_components.schoenmackers.ics_parser import WasteEvent  # noqa: E402
from custom_components.schoenmackers.reminder_manager import ReminderManager  # noqa: E402
from custom_components.schoenmackers.reminders import Reminder, rotation_is_my_turn, rotation_status  # noqa: E402

TZ = ha_stubs.TZ
CoreState = sys.modules["homeassistant.core"].CoreState


def ev(day, summary, waste_type):
    return WasteEvent(f"{summary}-{day}", summary, "", day, day + timedelta(days=1), waste_type)


class FakeCoordinator:
    municipality = "Musterstadt"
    address = "Musterstr. 1"
    data = [
        ev(date(2027, 1, 12), "Restabfall", "restmuell"),
        ev(date(2027, 1, 12), "Papierabfall", "papier"),
        ev(date(2027, 1, 19), "Bioabfall", "bio"),
    ]


def make(options, state=CoreState.running):
    ha_stubs.reset()
    ha_stubs.Store._db = {}
    hass = sys.modules["homeassistant.core"].HomeAssistant()
    hass.state = state
    entry = ha_stubs.FakeEntry(options=options)
    return ReminderManager(hass, entry, FakeCoordinator()), entry


def at(day, hh, mm=0):
    return datetime(2027, 1, day, hh, mm, tzinfo=TZ)


async def run(callback, when):
    """Fire a timer callback at ``when`` (the manager reads the clock from Home Assistant)."""
    ha_stubs.World.now = when
    await callback(when)


async def main():
    # --- Zuständigkeitsrotation: monatlich und wöchentlich, anhand des Abholdatums
    monthly = {
        "rotation_enabled": True, "rotation_party_count": 3,
        "rotation_my_party": 2, "rotation_start_party": 2,
        "rotation_mode": "monthly", "rotation_start_date": "2027-01-01",
    }
    assert rotation_is_my_turn(monthly, date(2027, 1, 31))
    assert not rotation_is_my_turn(monthly, date(2027, 2, 1))
    assert rotation_is_my_turn(monthly, date(2027, 4, 1))
    assert not rotation_is_my_turn(monthly, date(2026, 12, 31))

    weekly = {
        "rotation_enabled": True, "rotation_party_count": 3,
        "rotation_my_party": 2, "rotation_start_party": 1,
        "rotation_mode": "weekly", "rotation_start_date": "2027-01-06",
        "rotation_weekday": 2,
    }
    assert not rotation_is_my_turn(weekly, date(2027, 1, 6))
    assert rotation_is_my_turn(weekly, date(2027, 1, 13))
    assert not rotation_is_my_turn(weekly, date(2027, 1, 20))
    assert rotation_is_my_turn({"rotation_enabled": False}, date(2027, 1, 6))

    monthly_party_two = {
        "rotation_enabled": True, "rotation_party_count": 3,
        "rotation_my_party": 2, "rotation_start_party": 1,
        "rotation_mode": "monthly", "rotation_start_date": "2027-01-01",
    }
    january_status = rotation_status(monthly_party_two, date(2027, 1, 15))
    assert january_status["active_party"] == 1
    assert january_status["is_my_turn"] is False
    assert january_status["next_my_turn"] == date(2027, 2, 1)
    february_status = rotation_status(monthly_party_two, date(2027, 2, 1))
    assert february_status["active_party"] == 2
    assert february_status["is_my_turn"] is True
    assert february_status["my_turn_since"] == date(2027, 2, 1)
    assert february_status["next_my_turn"] == date(2027, 5, 1)

    weekly_status = rotation_status(weekly, date(2027, 1, 6))
    assert weekly_status["active_party"] == 1
    assert weekly_status["next_my_turn"] == date(2027, 1, 13)
    weekly_second_party = rotation_status(weekly, date(2027, 1, 13))
    assert weekly_second_party["active_party"] == 2
    assert weekly_second_party["is_my_turn"] is True
    assert weekly_second_party["next_my_turn"] == date(2027, 2, 3)

    # Wenn der Starttag nicht dem gewählten Wechseltag entspricht,
    # erfolgt der erste Wechsel am ersten gewählten Wochentag danach.
    weekly_from_thursday = {
        "rotation_enabled": True, "rotation_party_count": 3,
        "rotation_my_party": 2, "rotation_start_party": 1,
        "rotation_mode": "weekly", "rotation_start_date": "2027-01-07",
        "rotation_weekday": 2,
    }
    assert not rotation_is_my_turn(weekly_from_thursday, date(2027, 1, 12))
    assert rotation_is_my_turn(weekly_from_thursday, date(2027, 1, 13))
    assert rotation_status(weekly_from_thursday, date(2027, 1, 12))["next_my_turn"] == date(2027, 1, 13)

    # Jeder Wochentag ist ein gültiger, eigenständiger Wechselzeitpunkt.
    start = date(2027, 1, 1)  # Freitag
    for selected_weekday in range(7):
        options = {
            "rotation_enabled": True, "rotation_party_count": 3,
            "rotation_my_party": 2, "rotation_start_party": 1,
            "rotation_mode": "weekly", "rotation_start_date": start.isoformat(),
            "rotation_weekday": str(selected_weekday),
        }
        offset = (selected_weekday - start.weekday()) % 7 or 7
        handover = start + timedelta(days=offset)
        assert not rotation_is_my_turn(options, handover - timedelta(days=1))
        assert rotation_is_my_turn(options, handover)

    # --- nichts aktiviert: keine Timer
    m, _ = make({})
    await m.async_start()
    assert ha_stubs.World.timers == []

    # --- beide Erinnerungen, freie Uhrzeiten
    opts = {
        "reminder_eve_enabled": True, "reminder_eve_time": "19:15:00",
        "reminder_day_enabled": True, "reminder_day_time": "06:30:00",
        "notify_services": ["mobile_app_pixel"], "notify_entities": ["notify.familie"],
        "notify_persistent": True,
    }
    m, _ = make(opts)
    await m.async_start()
    timers = sorted((t[3]["hour"], t[3]["minute"]) for t in ha_stubs.World.timers)
    assert timers == [(6, 30), (19, 15)], timers

    # --- Vortag 11.1. 19:15 -> meldet den 12.1. (Restmüll + Papier), alle Ziele
    eve = next(t for t in ha_stubs.World.timers if t[3]["hour"] == 19)[1]
    await run(eve, at(11, 19, 15))
    services = [(d, s) for d, s, _ in ha_stubs.World.calls]
    assert services == [
        ("notify", "mobile_app_pixel"), ("notify", "send_message"),
        ("persistent_notification", "create"),
    ], services
    assert ha_stubs.World.calls[0][2] == {"title": "Müllabfuhr morgen", "message": "Morgen wird abgeholt: Restmüll und Papier."}
    assert ha_stubs.World.targets[1] == {"entity_id": ["notify.familie"]}
    assert "entity_id" not in ha_stubs.World.calls[1][2]
    name, data = ha_stubs.World.fired[0]
    assert name == "schoenmackers_reminder" and data["waste_keys"] == ["restmuell", "papier"]
    assert data["date"] == "2027-01-12" and data["reminder"] == "eve" and data["test"] is False

    # --- derselbe Slot feuert nicht doppelt (auch nicht nach Neustart: Protokoll ist gespeichert)
    n = len(ha_stubs.World.calls)
    await run(eve, ha_stubs.World.now)
    assert len(ha_stubs.World.calls) == n
    m2 = ReminderManager(m.hass, m.entry, FakeCoordinator())
    m2.settings = m.settings
    await m2.async_start()
    await m2._async_fire(m2.settings.reminders[0], date(2027, 1, 11))
    assert len(ha_stubs.World.calls) == n

    # --- Abholtag 12.1. 06:30 -> "Heute"
    day = next(t for t in ha_stubs.World.timers if t[3]["hour"] == 6)[1]
    await run(day, at(12, 6, 30))
    assert ha_stubs.World.calls[n][2]["message"].startswith("Heute wird abgeholt")

    # --- Tag ohne Abholung: nichts
    n = len(ha_stubs.World.calls)
    await run(eve, at(13, 19, 15))      # 13.1. -> Zieltag 14.1.: keine Abholung
    assert len(ha_stubs.World.calls) == n

    # --- Müllarten-Filter: nur Bio -> am 11.1. nichts (12.1. hat Rest/Papier)
    m, _ = make({**opts, "reminder_waste_types": ["bio"]})
    await m.async_start()
    eve = next(t for t in ha_stubs.World.timers if t[3]["hour"] == 19)[1]
    await run(eve, at(11, 19, 15))
    assert ha_stubs.World.calls == []
    await run(eve, at(18, 19, 15))      # 18.1. -> 19.1. Bio
    assert ha_stubs.World.calls[0][2]["message"] == "Morgen wird abgeholt: Bioabfall."

    # --- Teilfehler: erfolgreiche Ziele werden gespeichert, nur das kaputte Ziel
    # wird erneut versucht. Das Erinnerungsereignis kommt erst nach kompletter Zustellung.
    m, entry = make(opts)
    await m.async_start()
    ha_stubs.World.fail_services = {"notify.mobile_app_pixel"}
    eve = next(t for t in ha_stubs.World.timers if t[3]["hour"] == 19)[1]
    await run(eve, at(11, 19, 15))
    assert ("notify", "send_message") in [(d, s) for d, s, _ in ha_stubs.World.calls]
    assert ("persistent_notification", "create") in [(d, s) for d, s, _ in ha_stubs.World.calls]
    assert ha_stubs.World.fired == []
    assert "eve:2027-01-12" not in m._sent
    assert m._delivered["eve:2027-01-12"] == {
        "entities:notify.familie", "persistent_notification"
    }
    retry_timer = next(t for t in ha_stubs.World.timers if t[0] == "later")
    assert retry_timer[2][0] == timedelta(minutes=5)

    # Der Teilzustand ist persistent und überlebt einen Neustart des Managers.
    m.async_stop()
    m2 = ReminderManager(m.hass, entry, FakeCoordinator())
    await m2.async_start()
    assert m2._delivered["eve:2027-01-12"] == {
        "entities:notify.familie", "persistent_notification"
    }
    ha_stubs.World.fail_services = set()
    ha_stubs.World.now = at(11, 19, 20)
    await m2._async_fire(m2.settings.reminders[0], date(2027, 1, 11))
    # Nach dem Neustart wird nur notify.mobile_app_pixel erneut aufgerufen.
    assert [(d, s) for d, s, _ in ha_stubs.World.calls][-1] == ("notify", "mobile_app_pixel")
    assert "eve:2027-01-12" in m2._sent
    assert "eve:2027-01-12" not in m2._delivered
    assert len(ha_stubs.World.fired) == 1

    # --- Während des Integrations-Setups kann HA noch not_running sein.
    # Auch dann muss das Nachholen für den vollständigen Start registriert werden.
    m, entry = make(opts, state=CoreState.not_running)
    await m.async_start()
    assert len(ha_stubs.World.started_cbs) == 1
    ha_stubs.World.now = at(11, 20, 0)
    ha_stubs.World.started_cbs[0](m.hass)
    await entry.tasks[0]
    assert len(ha_stubs.World.fired) == 1 and ha_stubs.World.fired[0][1]["reminder"] == "eve"

    # --- Nachholen nach Neustart: nur beim Start, nur im Zeitfenster
    m, entry = make(opts, state=CoreState.starting)
    await m.async_start()
    assert len(ha_stubs.World.started_cbs) == 1
    ha_stubs.World.now = at(11, 20, 0)          # 45 min nach 19:15 -> nachholen
    ha_stubs.World.started_cbs[0](m.hass)
    await entry.tasks[0]
    assert len(ha_stubs.World.fired) == 1 and ha_stubs.World.fired[0][1]["reminder"] == "eve"

    m, entry = make(opts, state=CoreState.starting)
    await m.async_start()
    ha_stubs.World.now = at(11, 23, 0)          # 3 h 45 min danach -> zu spät
    ha_stubs.World.started_cbs[0](m.hass)
    await entry.tasks[0]
    assert ha_stubs.World.fired == []

    m, entry = make(opts, state=CoreState.running)   # Optionen gespeichert -> kein Nachholen
    await m.async_start()
    assert ha_stubs.World.started_cbs == []

    # --- Test-Button: nächster Termin, auch ohne Ziele sichtbar
    m, _ = make({})
    ha_stubs.World.now = at(10, 12, 0)
    await m.async_send_test()
    assert [(d, s) for d, s, _ in ha_stubs.World.calls] == [("persistent_notification", "create")]
    call = ha_stubs.World.calls[0][2]
    assert call["title"] == "Test – Müllabfuhr übermorgen", call["title"]
    assert ha_stubs.World.fired[0][1]["test"] is True
    # Test verbraucht keinen Erinnerungs-Slot
    assert m._sent == {}

    # --- Test-Erinnerung ignoriert die Zuständigkeitsrotation
    rotation_options = {
        "rotation_enabled": True, "rotation_party_count": 3,
        "rotation_my_party": 2, "rotation_start_party": 1,
        "rotation_mode": "monthly", "rotation_start_date": "2027-01-01",
        "notify_persistent": True,
    }
    m, _ = make(rotation_options)
    ha_stubs.World.now = at(10, 12, 0)
    await m._async_fire(
        Reminder("eve", 1, time(18, 0)), date(2027, 1, 11)
    )
    assert ha_stubs.World.calls == []   # Partei 1 ist am 12.01. zuständig
    await m.async_send_test()
    assert [(d, s) for d, s, _ in ha_stubs.World.calls] == [
        ("persistent_notification", "create")
    ]

    # --- stoppen
    m, _ = make(opts)
    await m.async_start()
    m.async_stop()
    assert ha_stubs.World.timers == []
    print("OK: reminders schedule, dedupe, filter, targets, catch-up, test button")


asyncio.run(main())
