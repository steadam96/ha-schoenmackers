"""Coordinator behaviour with stubbed Home Assistant: cache, fallback, retry, tick."""
import asyncio
from datetime import date, datetime, timedelta

from _pkg import load_package
import ha_stubs

world = ha_stubs.install()
load_package()

from custom_components.schoenmackers import coordinator as coord_mod  # noqa: E402
from custom_components.schoenmackers.ics_parser import WasteEvent  # noqa: E402

TZ = ha_stubs.TZ
UpdateFailed = coord_mod.UpdateFailed


def make_events(uid_prefix="u"):
    out = []
    for i, d in enumerate((date(2027, 1, 12), date(2027, 1, 26), date(2027, 2, 9))):
        out.append(WasteEvent(f"{uid_prefix}{i}", "Restabfall", "", d, d + timedelta(days=1), "restmuell"))
    return out


class Net:
    """Controllable replacement for async_load_calendar."""
    def __init__(self):
        self.calls = 0
        self.fail = False
        self.uid = "net"
        self.source = "ICS"

    async def __call__(self, *args, **kwargs):
        self.calls += 1
        if self.fail:
            raise ValueError("Schönmackers down")
        return make_events(self.uid), self.source, []


def fresh(options=None):
    ha_stubs.reset()  # leert Timer/Aufrufe, setzt die Uhr zurück
    hass = sys_hass()
    net = Net()
    coord_mod.async_load_calendar = net
    return coord_mod.SchoenmackersCoordinator(hass, ha_stubs.FakeEntry()), net


def sys_hass():
    import sys
    return sys.modules["homeassistant.core"].HomeAssistant()


def fire(kind):
    """Pop a registered timer like Home Assistant does when it fires; return its action."""
    timer = next(t for t in ha_stubs.World.timers if t[0] == kind)
    ha_stubs.World.timers.remove(timer)
    return timer[1]


def kinds():
    return sorted(t[0] for t in ha_stubs.World.timers)


async def main():
    ha_stubs.Store._db = {}

    # --- Gerät pro Adresse
    c, net = fresh()
    assert c.device_info["identifiers"] == {("schoenmackers", "1_2_3_4")}
    assert c.device_name == "Schönmackers Musterstadt – Musterstr. 1", c.device_name
    assert c.legacy_device_identifier == ("schoenmackers", "musterstadt")

    # --- Erster Start: Download, Cache wird geschrieben, Diagnose gesetzt
    await c.async_config_entry_first_refresh()
    assert net.calls == 1 and c.source == "ICS" and not c.from_cache
    assert c.last_checked == ha_stubs.World.now
    assert [e.uid for e in c.data] == ["net0", "net1", "net2"]

    # --- Neustart im selben Monat: nur Cache, kein Netz
    c2, net2 = fresh()
    await c2.async_config_entry_first_refresh()
    assert net2.calls == 0 and c2.from_cache and c2.source == "ICS"
    assert [e.uid for e in c2.data] == ["net0", "net1", "net2"]

    # --- Neustart im Folgemonat, Server erreichbar: Download, UIDs bleiben stabil
    c3, net3 = fresh()
    ha_stubs.World.now = datetime(2027, 2, 2, 12, 0, tzinfo=TZ)
    net3.uid = "rotated"
    await c3.async_config_entry_first_refresh()
    assert net3.calls == 1 and not c3.from_cache
    assert [e.uid for e in c3.data] == ["net0", "net1", "net2"], [e.uid for e in c3.data]
    assert c3.last_diff.unchanged == 3 and c3.last_diff.added == 0

    # --- Neustart im Folgemonat, Server DOWN: alter Cache statt Fehlschlag (Kernfix A2)
    ha_stubs.Store._db = {}
    c4, net4 = fresh()
    await c4.async_config_entry_first_refresh()          # Cache vom Januar anlegen
    c5, net5 = fresh()
    ha_stubs.World.now = datetime(2027, 2, 2, 12, 0, tzinfo=TZ)
    net5.fail = True
    await c5.async_config_entry_first_refresh()
    assert c5.data and c5.from_cache and c5.source == "ICS"
    assert c5.last_refresh_error and "down" in c5.last_refresh_error
    assert "later" not in kinds()                         # Setup-Refresh läuft vor der Zeitplanung
    c5.async_start_scheduling()
    assert "later" in kinds(), kinds()                    # Retry wird beim Start nachregistriert

    # --- Ohne jeden Cache und Server down: Fehler (HA wiederholt das Setup selbst)
    ha_stubs.Store._db = {}
    c6, net6 = fresh()
    net6.fail = True
    try:
        await c6.async_config_entry_first_refresh()
        raise AssertionError("UpdateFailed erwartet")
    except UpdateFailed:
        pass
    assert "later" not in kinds()                         # kein verwaister Timer

    # --- Monatlicher Abgleich schlägt fehl: Daten bleiben, Retry geplant; danach Erfolg
    ha_stubs.Store._db = {}
    c7, net7 = fresh()
    c7.async_start_scheduling()
    await c7.async_config_entry_first_refresh()
    assert kinds() == ["point", "time"], kinds()          # Monatslauf + Tagesticks
    net7.fail = True
    await fire("point")(ha_stubs.World.now)
    assert c7.data and kinds() == ["later", "point", "time"], kinds()   # Retry + nächster Monatslauf
    net7.fail = False
    await fire("later")(ha_stubs.World.now)
    assert kinds() == ["point", "time"] and c7.last_refresh_error is None, kinds()

    # --- Tagesticks benachrichtigen die Entitäten ohne Netzzugriff
    before = c7.updates
    calls = net7.calls
    c7._async_daily_tick(ha_stubs.World.now)
    assert c7.updates == before + 1 and net7.calls == calls
    time_timer = next(t for t in ha_stubs.World.timers if t[0] == "time")
    assert time_timer[3] == {"hour": 0, "minute": 0, "second": 5}, time_timer[3]

    # --- Stoppen räumt alle Timer ab und verhindert Neuplanung
    c7.async_stop_scheduling()
    assert kinds() == []
    c7._schedule_monthly()
    assert kinds() == []

    # --- PDF-Quelle wird als nicht adressgenau erkennbar
    ha_stubs.Store._db = {}
    c8, net8 = fresh()
    net8.source = "PDF"
    await c8.async_config_entry_first_refresh()
    assert c8.source == "PDF"
    print("OK: coordinator cache, stale-cache fallback, retry, daily tick, device identity")


asyncio.run(main())
