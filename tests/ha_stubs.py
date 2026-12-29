"""Minimal Home Assistant stand-ins to exercise coordinator/reminder logic offline.

These stubs only mimic the small API surface the integration uses. They cannot
prove compatibility with a real Home Assistant; they check the integration's own logic.
"""
from datetime import datetime, timedelta
import enum
import sys
import types
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")


class World:
    """Mutable test state."""
    now = datetime(2027, 1, 10, 12, 0, tzinfo=TZ)
    timers: list = []            # (kind, args)
    calls: list = []             # service calls
    fired: list = []             # bus events
    fail_services: set = set()
    started_cbs: list = []
    targets: list = []           # target= argument of each service call
    services: dict = {}          # registered services per domain (for the options flow)


class Store:
    """In-memory replacement for helpers.storage.Store (shared across instances)."""
    _db: dict = {}

    def __init__(self, hass, version, key):
        self.key = key

    async def async_load(self):
        return Store._db.get(self.key)

    async def async_save(self, data):
        Store._db[self.key] = data


def reset():
    World.timers, World.calls, World.fired, World.started_cbs = [], [], [], []
    World.targets, World.services = [], {}
    World.fail_services = set()
    World.now = datetime(2027, 1, 10, 12, 0, tzinfo=TZ)


def _module(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    parent, _, child = name.rpartition(".")
    if parent in sys.modules:
        setattr(sys.modules[parent], child, mod)
    return mod


def install():
    reset()

    _module("aiohttp", ClientError=type("ClientError", (Exception,), {}),
            ClientSession=object, ClientTimeout=lambda **kw: None)

    class CoreState(enum.Enum):
        not_running = "not_running"
        starting = "starting"
        running = "running"

    class Services:
        async def async_call(self, domain, service, data=None, blocking=False, target=None, context=None):
            World.calls.append((domain, service, data))
            World.targets.append(target)
            if f"{domain}.{service}" in World.fail_services:
                raise RuntimeError("boom")

        def async_services_for_domain(self, domain):
            return dict(World.services.get(domain, {}))

    class Bus:
        def async_fire(self, name, data):
            World.fired.append((name, data))

    class HomeAssistant:
        def __init__(self):
            self.services = Services()
            self.bus = Bus()
            self.state = CoreState.running
            self.data = {}

    _module("homeassistant")
    _module("homeassistant.core", HomeAssistant=HomeAssistant, callback=lambda f: f, CoreState=CoreState)
    class AbortFlow(Exception):
        def __init__(self, reason):
            super().__init__(reason)
            self.reason = reason

    class _FlowBase:
        hass = None

        def __init_subclass__(cls, domain=None, **kwargs):
            super().__init_subclass__(**kwargs)

        def async_show_form(self, **kwargs):
            return {"type": "form", **kwargs}

        def async_create_entry(self, **kwargs):
            return {"type": "create_entry", **kwargs}

        def add_suggested_values_to_schema(self, schema, suggested):
            self.suggested = dict(suggested)
            return schema

    class ConfigFlow(_FlowBase):
        configured_ids: set = set()

        async def async_set_unique_id(self, unique_id):
            self.unique_id = unique_id

        def _abort_if_unique_id_configured(self):
            if self.unique_id in ConfigFlow.configured_ids:
                raise AbortFlow("already_configured")

    class OptionsFlow(_FlowBase):
        config_entry = None

    _module("homeassistant.config_entries", ConfigEntry=object, ConfigFlow=ConfigFlow,
            OptionsFlow=OptionsFlow, AbortFlow=AbortFlow)
    sys.modules["homeassistant"].config_entries = sys.modules["homeassistant.config_entries"]
    _module("homeassistant.helpers")
    _module("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda hass: object())

    class DeviceEntryType(enum.Enum):
        SERVICE = "service"

    _module("homeassistant.helpers.device_registry", DeviceEntryType=DeviceEntryType,
            DeviceInfo=lambda **kw: kw)

    def _timer(kind):
        def register(hass, action, *args, **kwargs):
            entry = (kind, action, args, kwargs)
            World.timers.append(entry)
            return lambda: World.timers.remove(entry) if entry in World.timers else None
        return register

    def async_call_later(hass, delay, action):
        return _timer("later")(hass, action, delay)

    _module("homeassistant.helpers.event",
            async_call_later=async_call_later,
            async_track_point_in_time=_timer("point"),
            async_track_time_change=_timer("time"))

    def async_at_started(hass, cb):
        World.started_cbs.append(cb)
        return lambda: None

    _module("homeassistant.helpers.start", async_at_started=async_at_started)

    _module("homeassistant.helpers.storage", Store=Store)

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, hass, logger, *, config_entry=None, name=None, update_interval=None, always_update=True):
            self.hass, self.config_entry, self.name = hass, config_entry, name
            self.always_update = always_update
            self.data = None
            self.listeners = []
            self.updates = 0

        async def async_config_entry_first_refresh(self):
            self.data = await self._async_update_data()

        async def async_request_refresh(self):
            try:
                self.data = await self._async_update_data()
            except UpdateFailed:
                pass

        def async_update_listeners(self):
            self.updates += 1

        def async_add_listener(self, cb, context=None):
            self.listeners.append(cb)
            return lambda: self.listeners.remove(cb)

    class CoordinatorEntity:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

    _module("homeassistant.helpers.update_coordinator",
            DataUpdateCoordinator=DataUpdateCoordinator, UpdateFailed=UpdateFailed,
            CoordinatorEntity=CoordinatorEntity)

    class _Enum(enum.Enum):
        DATE = "date"
        TIMESTAMP = "timestamp"
        DIAGNOSTIC = "diagnostic"
        CONFIG = "config"

    class _Base:
        pass

    _module("homeassistant.const", EntityCategory=_Enum)
    _module("homeassistant.components")
    _module("homeassistant.components.sensor", SensorEntity=_Base, SensorDeviceClass=_Enum)
    _module("homeassistant.components.binary_sensor", BinarySensorEntity=_Base)
    _module("homeassistant.components.button", ButtonEntity=_Base)
    _module("homeassistant.components.calendar", CalendarEntity=_Base,
            CalendarEvent=lambda **kw: kw)
    _module("homeassistant.helpers.entity_platform", AddEntitiesCallback=object)

    class _Selector:
        def __init__(self, config=None):
            self.config = config

    class _Config:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class SelectSelectorMode(enum.Enum):
        DROPDOWN = "dropdown"
        LIST = "list"

    class NumberSelectorMode(enum.Enum):
        BOX = "box"

    _module("homeassistant.helpers.selector",
            BooleanSelector=_Selector, TimeSelector=_Selector, DateSelector=_Selector,
            NumberSelector=_Selector, NumberSelectorConfig=_Config,
            NumberSelectorMode=NumberSelectorMode,
            EntitySelector=_Selector, SelectSelector=_Selector,
            EntitySelectorConfig=_Config, SelectSelectorConfig=_Config,
            SelectSelectorMode=SelectSelectorMode)

    try:
        import voluptuous  # noqa: F401
    except ImportError:
        class _Marker:
            def __init__(self, key, default=None, **kwargs):
                self.schema = key

            def __hash__(self):
                return hash(self.schema)

            def __eq__(self, other):
                return getattr(other, "schema", other) == self.schema

        class Schema:
            def __init__(self, schema, **kwargs):
                self.schema = schema

        _module("voluptuous", Schema=Schema, Required=_Marker, Optional=_Marker)

    class _Registry:
        registered: set = set()

        def async_get_entity_id(self, domain, platform, unique_id):
            return "sensor.x" if unique_id in _Registry.registered else None

    _Registry.registered = set()
    _module("homeassistant.helpers.entity_registry", async_get=lambda hass: _Registry())
    sys.modules["homeassistant.helpers.entity_registry"].Registry = _Registry

    _module("homeassistant.util")
    dt = _module("homeassistant.util.dt",
                 now=lambda: World.now,
                 get_default_time_zone=lambda: TZ)
    sys.modules["homeassistant.util"].dt = dt
    return World


class FakeEntry:
    def __init__(self, data=None, options=None):
        self.entry_id = "entry1"
        self.data = data or {
            "municipality": "Musterstadt", "municipality_id": "1", "district_id": "2",
            "street_id": "3", "house_number_id": "4",
            "street": "Musterstr.", "house_number": "1",
        }
        self.options = options or {}
        self.runtime_data = None
        self.tasks = []

    def async_create_background_task(self, hass, coro, name):
        self.tasks.append(coro)
        return coro
