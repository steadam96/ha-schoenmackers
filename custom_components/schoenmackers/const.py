"""Constants for the Schönmackers integration."""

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
ICS_LANDING_PAGE = "https://www.schoenmackers.de/rund-um-service/muellalarm/"
CALENDAR_INDEX_PAGE = "https://www.schoenmackers.de/rund-um-service-abfallkalender-2/"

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

WASTE_TYPES = {
    "restmuell": {
        "name": "Restmüll",
        "icon": "mdi:trash-can-outline",
        "color": "#616161",
        "patterns": ("restabfall", "restmüll", "restmuell", "restmull"),
    },
    "bio": {
        "name": "Bioabfall",
        "icon": "mdi:leaf",
        "color": "#388E3C",
        "patterns": ("bioabfall", "biomüll", "biomuell", "biomull"),
    },
    "gelb": {
        "name": "Gelbe Tonne",
        "icon": "mdi:recycle",
        "color": "#D6A500",
        "patterns": (
            "leichtverpackung", "leicht-verpackung", "gelbe tonne", "gelber sack",
            "leichtverpackungen",
        ),
    },
    "papier": {
        "name": "Papier",
        "icon": "mdi:newspaper-variant-outline",
        "color": "#1976D2",
        "patterns": ("papierabfall", "altpapier", "papier"),
    },
    "schadstoffe": {
        "name": "Schadstoffe",
        "icon": "mdi:biohazard",
        "color": "#D84315",
        "patterns": ("schadstoff", "schadstoffe", "schadstoffmobil", "schad-stoff"),
    },
    "tannenbaum": {
        "name": "Tannenbaum",
        "icon": "mdi:pine-tree",
        "color": "#2E7D32",
        "patterns": ("tannenbaum", "tannen-bäume", "tannenbäume", "weihnachtsbaum"),
    },
    "gruenschnitt": {
        "name": "Grünschnitt",
        "icon": "mdi:tree",
        "color": "#558B2F",
        "patterns": ("grünschnitt", "gruenschnitt"),
    },
    "sperrmuell": {
        "name": "Sperrmüll",
        "icon": "mdi:sofa-outline",
        "color": "#7B1FA2",
        "patterns": ("sperrmüll", "sperrmuell", "sperrgut"),
    },
}
