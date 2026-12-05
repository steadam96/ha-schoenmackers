"""Constants for the Schönmackers integration."""

from datetime import timedelta

DOMAIN = "schoenmackers"
PLATFORMS = ["calendar", "sensor"]

CONF_MUNICIPALITY = "municipality"
CONF_ICS_URL = "ics_url"
CONF_MUNICIPALITY_ID = "municipality_id"
CONF_DISTRICT_ID = "district_id"
CONF_STREET_ID = "street_id"
CONF_HOUSE_NUMBER_ID = "house_number_id"
CONF_DISTRICT = "district"
CONF_STREET = "street"
CONF_HOUSE_NUMBER = "house_number"

DEFAULT_NAME = "Schönmackers"
DEFAULT_SCAN_INTERVAL = timedelta(hours=12)
ICS_LANDING_PAGE = "https://www.schoenmackers.de/rund-um-service/muellalarm/"
CALENDAR_INDEX_PAGE = "https://www.schoenmackers.de/rund-um-service-abfallkalender-2/"

# Fallback list copied from the municipality list published on Schönmackers' ICS page.
# The integration still tries to read the live form/list first.
FALLBACK_MUNICIPALITIES = [
    "Aldenhoven", "Alpen", "Bad Münstereifel", "Bedburg-Hau", "Blankenheim",
    "Brüggen", "Dahlem", "Dinslaken", "Emmerich", "Erkelenz", "Euskirchen",
    "Gangelt", "Geilenkirchen", "Geldern", "Goch", "Grevenbroich", "Heinsberg",
    "Hellenthal", "Hückelhoven", "Hünxe", "Issum", "Jüchen", "Kaarst", "Kalkar",
    "Kall", "Kempen", "Kerpen", "Kevelaer", "Korschenbroich", "Krefeld",
    "Mechernich", "Meerbusch", "Merzenich", "Moers", "Nettersheim",
    "Neukirchen-Vluyn", "Neuss", "Pulheim", "Rees", "Rheurdt",
    "Rommerskirchen", "Schermbeck", "Schleiden", "Selfkant", "Sonsbeck",
    "Straelen", "Übach-Palenberg", "Uedem", "Viersen", "Voerde", "Weeze",
    "Wegberg", "Weilerswist", "Wesel", "Xanten", "Zülpich",
]

# Keep the keys stable for entity IDs; patterns are intentionally tolerant of spelling variants.
WASTE_TYPES = {
    "restmuell": {
        "name": "Restmüll",
        "icon": "mdi:trash-can",
        "patterns": ("restabfall", "restmüll", "restmuell", "restmull"),
    },
    "bio": {
        "name": "Bioabfall",
        "icon": "mdi:leaf",
        "patterns": ("bioabfall", "biomüll", "biomuell", "biomull"),
    },
    "gelb": {
        "name": "Gelbe Tonne",
        "icon": "mdi:recycle",
        "patterns": (
            "leichtverpackung", "leicht-verpackung", "gelbe tonne", "gelber sack",
            "leichtverpackungen",
        ),
    },
    "papier": {
        "name": "Papier",
        "icon": "mdi:newspaper-variant",
        "patterns": ("papierabfall", "altpapier", "papier"),
    },
    "schadstoffe": {
        "name": "Schadstoffe",
        "icon": "mdi:biohazard",
        "patterns": ("schadstoff", "schadstoffe", "schadstoffmobil", "schad-stoff"),
    },
    "tannenbaum": {
        "name": "Tannenbaum",
        "icon": "mdi:pine-tree",
        "patterns": ("tannenbaum", "tannen-bäume", "tannenbäume", "weihnachtsbaum"),
    },
    "gruenschnitt": {
        "name": "Grünschnitt",
        "icon": "mdi:tree",
        "patterns": ("grünschnitt", "gruenschnitt"),
    },
    "sperrmuell": {
        "name": "Sperrmüll",
        "icon": "mdi:sofa",
        "patterns": ("sperrmüll", "sperrmuell", "sperrgut"),
    },
}
