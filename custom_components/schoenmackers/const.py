"""Constants for the Schönmackers integration."""

DOMAIN = "schoenmackers"
PLATFORMS = ["calendar", "sensor", "binary_sensor", "button"]
VERSION = "0.5.6b0"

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

# Optionen für Erinnerungen
CONF_REMINDER_EVE_ENABLED = "reminder_eve_enabled"
CONF_REMINDER_EVE_TIME = "reminder_eve_time"
CONF_REMINDER_DAY_ENABLED = "reminder_day_enabled"
CONF_REMINDER_DAY_TIME = "reminder_day_time"
CONF_REMINDER_WASTE_TYPES = "reminder_waste_types"
CONF_NOTIFY_SERVICES = "notify_services"
CONF_NOTIFY_ENTITIES = "notify_entities"
CONF_NOTIFY_PERSISTENT = "notify_persistent"

# Zuständigkeitsrotation für Mehrparteienhäuser
CONF_ROTATION_ENABLED = "rotation_enabled"
CONF_ROTATION_PARTY_COUNT = "rotation_party_count"
CONF_ROTATION_MY_PARTY = "rotation_my_party"
CONF_ROTATION_START_PARTY = "rotation_start_party"
CONF_ROTATION_MODE = "rotation_mode"
CONF_ROTATION_START_DATE = "rotation_start_date"
CONF_ROTATION_WEEKDAY = "rotation_weekday"

DEFAULT_EVE_TIME = "18:00:00"
DEFAULT_DAY_TIME = "07:00:00"
EVENT_REMINDER = "schoenmackers_reminder"

# Wie viele Abholtage das Übersichts-Sensorattribut "upcoming" enthält
UPCOMING_PICKUP_DAYS = 14

CARD_URL = "/schoenmackers_static/schoenmackers-waste-card.js"
ICS_LANDING_PAGE = "https://www.schoenmackers.de/rund-um-service/muellalarm/"
SITE_ROOT = "https://www.schoenmackers.de"
# Startseiten für die PDF-Suche. Von dort wird zu weiteren Kalenderseiten
# (andere Jahre) gefolgt; {year} wird durch das gesuchte Jahr ersetzt.
CALENDAR_INDEX_PAGES = (
    f"{SITE_ROOT}/rund-um-service-abfallkalender/",
    f"{SITE_ROOT}/rund-um-service-abfallkalender-{{year}}/",
    f"{SITE_ROOT}/abfallkalender-{{year}}/",
)
MAX_INDEX_PAGES = 6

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

UNKNOWN_WASTE_KEY = "sonstige"
UNKNOWN_WASTE = {
    "name": "Sonstige",
    "icon": "mdi:delete-variant",
    "color": "#757575",
}
