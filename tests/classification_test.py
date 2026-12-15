"""The title decides the waste type; the description is only a fallback."""
from _pkg import load_package

load_package()

from custom_components.schoenmackers.ics_parser import classify_waste_type as c  # noqa: E402

assert c("Bioabfall", "Bitte kein Restabfall einfüllen") == "bio"
assert c("Leichtverpackungen", "kein Papier einwerfen") == "gelb"
assert c("Restabfall", "Restmülltonne") == "restmuell"
assert c("Abholung", "Papier") == "papier"          # Fallback auf die Beschreibung
assert c("Etwas anderes", "") is None
print("OK: classification prefers the title")
