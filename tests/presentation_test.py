"""Verify that each waste type has a stable icon and distinct color."""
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

from custom_components.schoenmackers.const import WASTE_TYPES  # noqa: E402

assert WASTE_TYPES
for key, definition in WASTE_TYPES.items():
    assert definition.get("icon", "").startswith("mdi:"), key
    assert len(definition.get("color", "")) == 7, key
    assert definition["color"].startswith("#"), key
assert len({item["color"] for item in WASTE_TYPES.values()}) == len(WASTE_TYPES)
print(f"OK: {len(WASTE_TYPES)} waste types have distinct MDI icons and colors")
