"""Smoke-test the PDF calendar parser's linear-text fallback."""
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

from custom_components.schoenmackers.pdf_parser import (  # noqa: E402
    _parse_lines,
    _parse_positioned_page,
)

rows = [
    (0, "Januar 2027"),
    (0, "04 MO BIOABFALL KW 01"),
    (0, "06 MI LEICHT-VERPACKUNGEN"),
    (0, "09 SA TANNEN-BÄUME (Symbol)"),
    (0, "11 MO PAPIERABFALL KW 02"),
    (0, "13 MI RESTABFALL"),
    (0, "27 MI RESTABFALL; SCHAD-STOFFE (Symbol)"),
]
events = _parse_lines(rows)
assert [(event.start.isoformat(), event.waste_type) for event in events] == [
    ("2027-01-04", "bio"),
    ("2027-01-06", "gelb"),
    ("2027-01-09", "tannenbaum"),
    ("2027-01-11", "papier"),
    ("2027-01-13", "restmuell"),
    ("2027-01-27", "restmuell"),
    ("2027-01-27", "schadstoffe"),
]
print(f"OK: {len(events)} PDF calendar events parsed")


class FakePage:
    """Minimal pypdf-like page exposing text fragments and coordinates."""

    def __init__(self, fragments):
        self.fragments = fragments

    def extract_text(self, visitor_text=None, **kwargs):
        if visitor_text is not None:
            for x, y, text in self.fragments:
                visitor_text(text, None, [1, 0, 0, 1, x, y], None, 10)
            return ""
        return ""


positioned = FakePage(
    [
        (40, 700, "Januar 2027"),
        (300, 700, "Februar 2027"),
        (40, 680, "04 MO BIOABFALL"),
        (300, 680, "01 MO PAPIERABFALL"),
        (40, 450, "Maerz 2027"),
        (300, 450, "April 2027"),
        (40, 430, "01 MO RESTABFALL"),
        (300, 430, "05 MO LEICHT-VERPACKUNGEN"),
    ]
)
positioned_events = _parse_positioned_page(positioned, 0)
assert [(event.start.isoformat(), event.waste_type) for event in positioned_events] == [
    ("2027-01-04", "bio"),
    ("2027-02-01", "papier"),
    ("2027-03-01", "restmuell"),
    ("2027-04-05", "gelb"),
]
print("OK: positioned PDF parser handles a multi-row month layout")
