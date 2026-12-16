"""Entity logic with stubbed Home Assistant: values follow the clock, dynamic sensors, buttons."""
import asyncio
from datetime import date, datetime, timedelta
import sys

from _pkg import load_package
import ha_stubs

world = ha_stubs.install()
load_package()

from custom_components.schoenmackers import binary_sensor, button, calendar, sensor  # noqa: E402,F401
from custom_components.schoenmackers.ics_parser import WasteEvent  # noqa: E402

TZ = ha_stubs.TZ


def ev(day, summary, waste_type):
    return WasteEvent(f"{summary}-{day}", summary, "", day, day + timedelta(days=1), waste_type)


class FakeReminders:
    def __init__(self):
        self.tests = 0

    async def async_send_test(self):
        self.tests += 1


class FakeCoordinator:
    municipality = "Musterstadt"
    address = "Musterstr. 1"
    unique_suffix = "1_2_3_4"
    device_info = {"identifiers": {("schoenmackers", "1_2_3_4")}}
    last_checked = datetime(2027, 1, 1, 4, 0, tzinfo=TZ)
    source = "ICS"
    from_cache = False
    last_refresh_error = None
    source_notes = []

    def __init__(self):
        self.reminders = FakeReminders()
        self.listeners = []
        self.data = [
            ev(date(2027, 1, 12), "Restabfall", "restmuell"),
            ev(date(2027, 1, 12), "Papierabfall", "papier"),
            ev(date(2027, 1, 26), "Restabfall", "restmuell"),
            ev(date(2027, 2, 2), "Bioabfall", "bio"),
        ]

    def async_add_listener(self, cb, context=None):
        self.listeners.append(cb)
        return lambda: self.listeners.remove(cb)


def at(month, day):
    return datetime(2027, month, day, 12, 0, tzinfo=TZ)


async def main():
    coord = FakeCoordinator()
    ha_stubs.World.now = at(1, 10)

    # --- Fraktionssensor folgt der Uhr, ohne dass der Coordinator etwas schreibt
    rest = sensor.SchoenmackersWasteSensor(coord, "restmuell", sensor.WASTE_TYPES["restmuell"])
    assert rest._attr_unique_id == "1_2_3_4_restmuell"
    assert rest.native_value == date(2027, 1, 12)
    assert rest.extra_state_attributes["days_until"] == 2
    ha_stubs.World.now = at(1, 13)                  # Abholung am 12.1. ist vorbei
    assert rest.native_value == date(2027, 1, 26)   # vor 0.5.1 hätte hier noch der 12.1. gestanden
    assert rest.extra_state_attributes["days_until"] == 13
    assert "following_pickup" not in rest.extra_state_attributes
    ha_stubs.World.now = at(1, 10)
    assert rest.extra_state_attributes["following_pickup"] == "2027-01-26"
    ha_stubs.World.now = at(1, 13)
    ha_stubs.World.now = at(1, 27)
    assert rest.native_value is None                # keine weiteren Restmüll-Termine

    # --- Übersichtssensor
    ha_stubs.World.now = at(1, 10)
    nxt = sensor.SchoenmackersNextPickupSensor(coord)
    assert nxt.native_value == date(2027, 1, 12)
    attrs = nxt.extra_state_attributes
    assert attrs["kind"] == "overview" and attrs["summary"] == "Restmüll und Papier"
    assert attrs["waste_keys"] == ["restmuell", "papier"] and attrs["days_until"] == 2
    assert [d["date"] for d in attrs["upcoming"]] == ["2027-01-12", "2027-01-26", "2027-02-02"]
    assert attrs["upcoming"][0]["waste"][0]["name"] == "Restmüll"
    ha_stubs.World.now = at(1, 13)
    assert nxt.native_value == date(2027, 1, 26)
    ha_stubs.World.now = at(3, 1)
    assert nxt.native_value is None and nxt.extra_state_attributes["upcoming"] == []

    # --- Binary-Sensoren heute / morgen: beide müssen auch dann stimmen,
    # wenn heute UND morgen eine Abholung stattfindet.
    today_event = ev(date(2027, 1, 11), "Bioabfall", "bio")
    coord.data.append(today_event)
    ha_stubs.World.now = at(1, 11)
    today = binary_sensor.SchoenmackersPickupBinarySensor(coord, "pickup_today", 0, "i")
    tomorrow = binary_sensor.SchoenmackersPickupBinarySensor(coord, "pickup_tomorrow", 1, "i")
    assert today.is_on and tomorrow.is_on
    assert today.extra_state_attributes["summary"] == "Bioabfall"
    assert tomorrow.extra_state_attributes["summary"] == "Restmüll und Papier"
    coord.data.remove(today_event)
    ha_stubs.World.now = at(1, 12)
    assert today.is_on and not tomorrow.is_on

    # --- Diagnose
    src = sensor.SchoenmackersSourceSensor(coord)
    assert src.native_value == "ICS"
    a = src.extra_state_attributes
    assert a["event_count"] == 4 and a["address_specific"] is True
    assert a["first_event"] == "2027-01-12" and a["last_event"] == "2027-02-02" and "last_error" not in a
    coord.source = "PDF"; coord.last_refresh_error = "x"
    coord.source_notes = ["nur Leichtverpackungen"]
    a = src.extra_state_attributes
    assert a["address_specific"] is False and a["last_error"] == "x"
    assert a["notes"] == ["nur Leichtverpackungen"]
    assert sensor.SchoenmackersLastCheckSensor(coord).native_value == coord.last_checked

    # --- Setup: Fraktionssensoren nur für vorhandene Arten, neue erscheinen später
    sys.modules["homeassistant.helpers.entity_registry"].Registry.registered = {"1_2_3_4_gruenschnitt"}
    hass = sys.modules["homeassistant.core"].HomeAssistant()
    added, unloads = [], []

    class Entry:
        entry_id = "e1"
        runtime_data = coord
        options = {
            "rotation_enabled": True, "rotation_party_count": 3,
            "rotation_my_party": 2, "rotation_start_party": 1,
            "rotation_mode": "monthly", "rotation_start_date": "2027-01-01",
        }

        def async_on_unload(self, fn):
            unloads.append(fn)

    def add(entities):
        added.extend(list(entities))

    ha_stubs.World.now = at(1, 15)
    await sensor.async_setup_entry(hass, Entry(), add)
    names = sorted(e._attr_name for e in added if hasattr(e, "waste_key"))
    # Restmüll, Papier, Bio (in den Daten) + Grünschnitt (bereits registriert)
    assert names == ["Bioabfall", "Grünschnitt", "Papier", "Restmüll"], names
    assert sum(1 for e in added if not hasattr(e, "waste_key")) == 4       # Übersicht + 2 Diagnose + Zuständigkeit
    rotation = next(e for e in added if isinstance(e, sensor.SchoenmackersRotationSensor))
    assert rotation.native_value == "Partei 1"
    assert rotation.extra_state_attributes["my_party"] == 2
    assert rotation.extra_state_attributes["next_my_turn"] == "2027-02-01"
    ha_stubs.World.now = at(2, 1)
    assert rotation.native_value == "Du bist zuständig"
    assert rotation.extra_state_attributes["is_my_turn"] is True
    assert len(coord.listeners) == 1

    coord.data.append(ev(date(2027, 12, 20), "Tannenbaum", "tannenbaum"))
    coord.listeners[0]()                                                   # nach einem Abgleich
    coord.listeners[0]()                                                   # kein Duplikat
    assert sorted(e._attr_name for e in added if hasattr(e, "waste_key")).count("Tannenbaum") == 1

    # --- Test-Button
    btn = button.SchoenmackersTestReminderButton(coord)
    await btn.async_press()
    assert coord.reminders.tests == 1
    print("OK: entities follow the clock, overview/diagnostic attributes, dynamic sensors, button")


asyncio.run(main())
