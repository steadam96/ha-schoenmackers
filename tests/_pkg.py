"""Import the integration package without importing its __init__ (needs Home Assistant)."""
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[1]


def load_package() -> None:
    root_pkg = types.ModuleType("custom_components")
    root_pkg.__path__ = [str(ROOT / "custom_components")]
    pkg = types.ModuleType("custom_components.schoenmackers")
    pkg.__path__ = [str(ROOT / "custom_components" / "schoenmackers")]
    sys.modules["custom_components"] = root_pkg
    sys.modules["custom_components.schoenmackers"] = pkg
