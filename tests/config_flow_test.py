"""Config and options flow with stubbed Home Assistant."""
import asyncio
from datetime import date, timedelta
import sys

from _pkg import load_package
import ha_stubs

world = ha_stubs.install()
load_package()

from custom_components.schoenmackers import config_flow  # noqa: E402
from custom_components.schoenmackers.ics_parser import WasteEvent  # noqa: E402

AbortFlow = sys.modules["homeassistant.config_entries"].AbortFlow
ConfigFlow = sys.modules["homeassistant.config_entries"].ConfigFlow
hass_cls = sys.modules["homeassistant.core"].HomeAssistant

EVENT = WasteEvent("a", "Restabfall", "", date(2027, 1, 5), date(2027, 1, 6), "restmuell")
SELECTION = {
    "municipality": "Musterstadt", "municipality_id": "1",
    "district": "Bezirk 2", "district_id": "2",
    "street": "Musterstr.", "street_id": "3",
    "house_number": "1", "house_number_id": "4",
}


def new_flow():
    ha_stubs.reset()
    ConfigFlow.configured_ids = set()
    flow = config_flow.SchoenmackersConfigFlow()
    flow.hass = hass_cls()
    flow._selection = dict(SELECTION)
    return flow


async def main():
    calls = []

    async def ok(session, municipality, tz, direct_ics_url=None, selections=None, hints=()):
        calls.append((municipality, selections, hints))
        return [EVENT], "ICS", []

    config_flow.async_load_calendar = ok
    config_flow.async_get_clientsession = lambda hass: object()

    # --- Erfolgreiche Einrichtung (hätte beim 3-Werte-Rückgabewert versagt)
    flow = new_flow()
    result = await flow._async_finish_setup()
    assert result["type"] == "create_entry", result
    assert result["title"] == "Schönmackers Musterstadt – Musterstr. 1", result["title"]
    assert result["data"]["municipality_id"] == "1" and result["data"]["street"] == "Musterstr."
    assert result["data"]["source"] == "ICS"
    assert flow.unique_id == "1_2_3_4"
    assert calls[-1] == ("Musterstadt", {"f_id_kommune": "1", "f_id_bezirk": "2", "f_id_strasse": "3", "f_id_strasse_hnr": "4"},
                         ("Bezirk 2", "Musterstr.")), calls[-1]

    # --- dieselbe Adresse nicht zweimal
    flow = new_flow()
    ConfigFlow.configured_ids = {"1_2_3_4"}
    try:
        await flow._async_finish_setup()
        raise AssertionError("AbortFlow erwartet")
    except AbortFlow as err:
        assert err.reason == "already_configured"

    # --- Kalender nicht abrufbar: Formular mit Fehler statt Eintrag
    async def broken(*args, **kwargs):
        raise ValueError("down")

    config_flow.async_load_calendar = broken
    flow = new_flow()
    result = await flow._async_finish_setup()
    assert result["type"] == "form" and result["step_id"] == "house_number"
    assert result["errors"] == {"base": "calendar_unavailable"}

    async def empty(*args, **kwargs):
        return [], "ICS", []

    config_flow.async_load_calendar = empty
    flow = new_flow()
    assert (await flow._async_finish_setup())["errors"] == {"base": "calendar_unavailable"}

    # --- Optionen: Dienstliste aus async_services_for_domain, veraltete Auswahl bleibt wählbar
    assert isinstance(config_flow.SchoenmackersConfigFlow.async_get_options_flow(None), config_flow.SchoenmackersOptionsFlow)
    ha_stubs.reset()
    ha_stubs.World.services = {"notify": {
        "mobile_app_handy": object(), "telegram": object(),
        "send_message": object(), "persistent_notification": object()}}
    options_flow = config_flow.SchoenmackersOptionsFlow()
    options_flow.hass = hass_cls()
    options_flow.config_entry = ha_stubs.FakeEntry(options={
        "reminder_eve_enabled": True, "reminder_eve_time": "19:45:00",
        "notify_services": ["nicht_mehr_vorhanden"]})
    form = await options_flow.async_step_init(None)
    assert form["type"] == "form" and form["step_id"] == "init"
    schema = form["data_schema"].schema
    by_key = {marker.schema: selector for marker, selector in schema.items()}
    assert set(by_key) == {
        "reminder_eve_enabled", "reminder_eve_time", "reminder_day_enabled", "reminder_day_time",
        "reminder_waste_types", "notify_services", "notify_entities", "notify_persistent",
        "rotation_enabled", "rotation_party_count", "rotation_my_party", "rotation_start_party",
        "rotation_mode", "rotation_start_date", "rotation_weekday"}
    values = [o["value"] for o in by_key["notify_services"].config.options]
    assert values == ["mobile_app_handy", "nicht_mehr_vorhanden", "telegram"], values   # ohne send_message
    waste_values = [o["value"] for o in by_key["reminder_waste_types"].config.options]
    assert "restmuell" in waste_values and "sonstige" in waste_values
    weekday_values = [o["value"] for o in by_key["rotation_weekday"].config.options]
    assert weekday_values == [str(number) for number in range(7)], weekday_values
    s = options_flow.suggested
    assert s["rotation_weekday"] == "2"
    assert s["reminder_eve_time"] == "19:45:00" and s["reminder_day_time"] == "07:00:00"   # gespeichert vor Standard
    assert s["reminder_eve_enabled"] is True and s["reminder_day_enabled"] is False
    saved = await options_flow.async_step_init({"reminder_day_enabled": True, "reminder_day_time": "06:15:00"})
    assert saved == {"type": "create_entry", "data": {"reminder_day_enabled": True, "reminder_day_time": "06:15:00"}}
    invalid = await options_flow.async_step_init({
        "rotation_enabled": True, "rotation_party_count": 2,
        "rotation_my_party": "3", "rotation_start_party": "1",
    })
    assert invalid["type"] == "form" and invalid["errors"] == {"base": "invalid_rotation"}
    print("OK: config flow (3-value loader result, unique id, errors) and options flow")


asyncio.run(main())
