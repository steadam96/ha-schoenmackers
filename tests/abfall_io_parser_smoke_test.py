"""Smoke-test the Abfall.IO widget parser without network access."""

from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
root_pkg = types.ModuleType("custom_components")
root_pkg.__path__ = [str(ROOT / "custom_components")]
sys.modules.setdefault("custom_components", root_pkg)
pkg = types.ModuleType("custom_components.schoenmackers")
pkg.__path__ = [str(ROOT / "custom_components" / "schoenmackers")]
sys.modules["custom_components.schoenmackers"] = pkg

from custom_components.schoenmackers.abfall_io import (  # noqa: E402
    _parse_html,
    _select_options,
    _checked_checkboxes,
    _selected_option_value,
    _with_action,
)

initial = """
<input type="hidden" name="f_posts_json[]" value="a:0:{}" />
<form>
  <input type="hidden" name="tokenabcdef0123456789abcdef012345" value="0123456789abcdef0123456789abcdef" />
  <select name="f_id_kommune">
    <option value="0">Bitte auswählen...</option>
    <option value="9001">Beispielhausen</option>
    <option value="9002">Musterstadt</option>
  </select>
</form>
"""
page = _parse_html(initial)
municipalities = _select_options(page, "f_id_kommune")
assert [(option.label, option.value) for option in municipalities] == [
    ("Beispielhausen", "9001"),
    ("Musterstadt", "9002"),
]
assert page.inputs[0]["name"] == "f_posts_json[]"

calendar_form = """
<input type="hidden" name="f_posts_json[]" value="serialized-state" />
<form>
  <input type="checkbox" name="f_id_abfalltyp_0" value="691" checked />
  <input type="checkbox" name="f_id_abfalltyp_1" value="695" checked />
  <input type="checkbox" name="f_id_abfalltyp_2" value="694" />
  <input type="hidden" name="f_abfallarten_index_max" value="3" />
  <input type="hidden" name="f_abfallarten" value="691,695,694" />
  <select name="f_zeitraum">
    <option value="20260101-20261231">2026</option>
    <option value="20270101-20271231">2027</option>
  </select>
  <select name="f_export_als">
    <option value="ics-action" selected>ICS</option>
  </select>
</form>
"""
page = _parse_html(calendar_form)
assert _checked_checkboxes(page) == [
    ("f_id_abfalltyp_0", "691"),
    ("f_id_abfalltyp_1", "695"),
]
assert _selected_option_value(page, "f_export_als") == "ics-action"
assert [option.value for option in page.selects["f_zeitraum"]] == [
    "20260101-20261231",
    "20270101-20271231",
]
assert "waction=export_ics" in _with_action(
    "https://api.abfall.io/?key=abc&modus=def", "export_ics"
)
print("OK: municipality, address and ICS export fields are parsed")
