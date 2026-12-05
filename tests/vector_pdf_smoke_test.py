"""Smoke-test vector-colour parsing with a four-column synthetic PDF."""
from pathlib import Path
import sys
import types
from io import BytesIO
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
root_pkg = types.ModuleType("custom_components")
root_pkg.__path__ = [str(ROOT / "custom_components")]
pkg = types.ModuleType("custom_components.schoenmackers")
pkg.__path__ = [str(ROOT / "custom_components" / "schoenmackers")]
sys.modules.setdefault("custom_components", root_pkg)
sys.modules["custom_components.schoenmackers"] = pkg

from custom_components.schoenmackers.pdf_parser import parse_pdf_calendar  # noqa: E402

buffer = BytesIO()
c = canvas.Canvas(buffer, pagesize=(800, 800))
legend = [
    ("RESTABFALL", (0.50, 0.50, 0.50)),
    ("LEICHT-VERPACKUNGEN", (1.0, 0.85, 0.0)),
    ("PAPIERABFALL", (0.1, 0.4, 0.8)),
    ("BIOABFALL", (0.55, 0.3, 0.1)),
]
for i, (label, colour) in enumerate(legend):
    y = 130 + i * 22
    c.setFillColorRGB(*colour)
    c.rect(710, 800-y-10, 12, 10, fill=1, stroke=0)
    c.setFillColorRGB(0, 0, 0)
    c.drawString(730, 800-y-8, label)

c.setFillColorRGB(0, 0, 0)
months = [("Januar", 60), ("Februar", 220), ("März", 380), ("April", 540)]
for month, x in months:
    c.drawString(x, 800-250, f"{month} 2027")

rows = [
    (4, "MO", 60, (0.55, 0.3, 0.1)),
    (1, "MO", 220, (0.1, 0.4, 0.8)),
    (1, "MO", 380, (0.50, 0.50, 0.50)),
    (5, "MO", 540, (1.0, 0.85, 0.0)),
]
for day, weekday, x, colour in rows:
    c.setFillColorRGB(0, 0, 0)
    c.drawString(x, 800-285, f"{day:02d}")
    c.drawString(x+24, 800-285, weekday)
    c.setFillColorRGB(*colour)
    c.rect(x+60, 800-287, 14, 8, fill=1, stroke=0)
c.save()

result = parse_pdf_calendar(buffer.getvalue())
actual = [(event.start.isoformat(), event.waste_type) for event in result]
expected = [
    ("2027-01-04", "bio"),
    ("2027-02-01", "papier"),
    ("2027-03-01", "restmuell"),
    ("2027-04-05", "gelb"),
]
assert actual == expected, actual
print(f"OK: {len(result)} vector-marked events parsed across four month columns")
