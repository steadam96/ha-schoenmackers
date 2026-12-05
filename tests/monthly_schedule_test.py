"""Tests for monthly first-of-month schedule calculation."""
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import sys, types
ROOT = Path(__file__).resolve().parents[1]
root_pkg = types.ModuleType("custom_components"); root_pkg.__path__ = [str(ROOT / "custom_components")]
sys.modules.setdefault("custom_components", root_pkg)
pkg = types.ModuleType("custom_components.schoenmackers"); pkg.__path__ = [str(ROOT / "custom_components" / "schoenmackers")]
sys.modules["custom_components.schoenmackers"] = pkg
from custom_components.schoenmackers.monthly_schedule import next_monthly_refresh
berlin = ZoneInfo("Europe/Berlin")
assert next_monthly_refresh(datetime(2026, 12, 5, 23, 0, tzinfo=berlin)) == datetime(2027, 1, 1, 4, 0, tzinfo=berlin)
assert next_monthly_refresh(datetime(2027, 1, 1, 3, 59, tzinfo=berlin)) == datetime(2027, 2, 1, 4, 0, tzinfo=berlin)
assert next_monthly_refresh(datetime(2027, 1, 1, 4, 0, tzinfo=berlin)) == datetime(2027, 2, 1, 4, 0, tzinfo=berlin)
assert next_monthly_refresh(datetime(2027, 12, 31, 8, 0, tzinfo=berlin)) == datetime(2028, 1, 1, 4, 0, tzinfo=berlin)
print("OK: monthly schedule always targets the next first of month at 04:00")
