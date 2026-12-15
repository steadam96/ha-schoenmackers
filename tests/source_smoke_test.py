"""Smoke-test the HTML form selector and payload builder without a network call."""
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

from custom_components.schoenmackers.source import (  # noqa: E402
    _FormParser,
    _find_matching_form,
    _form_payload,
)

html = '''
<form action="/calendar/export" method="post">
  <input type="hidden" name="action" value="download_calendar">
  <select name="municipality">
    <option value="">Bitte auswählen</option>
    <option value="MUSTER-42">Musterstadt</option>
    <option value="BEISPIEL-11">Beispielstadt</option>
  </select>
  <button type="submit" name="weiter" value="1">weiter</button>
</form>
'''
parser = _FormParser()
parser.feed(html)
match = _find_matching_form(parser.forms, "Musterstadt")
assert match is not None
form, select_name = match
payload = _form_payload(form, select_name, "Musterstadt")
assert payload["municipality"] == "MUSTER-42", payload
assert payload["action"] == "download_calendar", payload
assert payload["weiter"] == "1", payload
print("OK: municipality form selection and POST payload")
