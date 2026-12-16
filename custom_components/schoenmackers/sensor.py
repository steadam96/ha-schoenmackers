"""Sensors: per-fraction next pickup, overview, and diagnostics."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN, UPCOMING_PICKUP_DAYS, WASTE_TYPES
from .coordinator import SchoenmackersConfigEntry, SchoenmackersCoordinator
from .entity import SchoenmackersEntity
from .schedule import event_date, join_names
from .reminders import rotation_status


PARALLEL_UPDATES = 0

async def async_setup_entry(
    hass: HomeAssistant, entry: SchoenmackersConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data

    async_add_entities(
        [
            SchoenmackersNextPickupSensor(coordinator),
            SchoenmackersLastCheckSensor(coordinator),
            SchoenmackersSourceSensor(coordinator),
            SchoenmackersRotationSensor(coordinator, entry),
        ]
    )

    # Fraktionssensoren nur für Müllarten, die in den Daten vorkommen. Bereits
    # registrierte Sensoren (Installation bis 0.5.0) bleiben erhalten.
    known: set[str] = set()
    registry = er.async_get(hass)
    registered = {
        key
        for key in WASTE_TYPES
        if registry.async_get_entity_id("sensor", DOMAIN, f"{coordinator.unique_suffix}_{key}")
    }

    @callback
    def _async_add_waste_sensors() -> None:
        present = {event.waste_type for event in coordinator.data or [] if event.waste_type}
        new = [key for key in WASTE_TYPES if key in (present | registered) and key not in known]
        if new:
            known.update(new)
            async_add_entities(
                SchoenmackersWasteSensor(coordinator, key, WASTE_TYPES[key]) for key in new
            )

    _async_add_waste_sensors()
    # Neue Müllarten (z. B. Tannenbaum im Folgejahr) erscheinen nach einem Abgleich.
    entry.async_on_unload(coordinator.async_add_listener(_async_add_waste_sensors))


class SchoenmackersWasteSensor(SchoenmackersEntity, SensorEntity):
    """Next pickup date for one waste fraction."""

    _attr_device_class = SensorDeviceClass.DATE

    def __init__(self, coordinator: SchoenmackersCoordinator, waste_key: str, definition: dict) -> None:
        super().__init__(coordinator)
        self.waste_key = waste_key
        self.definition = definition
        self._attr_unique_id = f"{coordinator.unique_suffix}_{waste_key}"
        self._attr_name = definition["name"]
        self._attr_icon = definition["icon"]

    def _upcoming(self) -> list:
        """(date, event) pairs of this fraction from today on, one per day."""
        tz = dt_util.get_default_time_zone()
        today = self.today
        seen: dict[date, Any] = {}
        for event in self.coordinator.data or []:
            if event.waste_type != self.waste_key:
                continue
            day = event_date(event.start, tz)
            if day >= today and day not in seen:
                seen[day] = event
        return sorted(seen.items(), key=lambda pair: pair[0])

    @property
    def native_value(self) -> date | None:
        upcoming = self._upcoming()
        return upcoming[0][0] if upcoming else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        upcoming = self._upcoming()
        attrs: dict[str, Any] = {
            "municipality": self.coordinator.municipality,
            "address": self.coordinator.address,
            "waste_type": self.definition["name"],
            "waste_key": self.waste_key,
            "icon": self.definition["icon"],
            "color": self.definition["color"],
        }
        if upcoming:
            first_day, first_event = upcoming[0]
            attrs["days_until"] = (first_day - self.today).days
            attrs["next_pickup"] = first_day.isoformat()
            attrs["next_summary"] = first_event.summary
            if len(upcoming) > 1:
                attrs["following_pickup"] = upcoming[1][0].isoformat()
        return attrs


class SchoenmackersNextPickupSensor(SchoenmackersEntity, SensorEntity):
    """Overview: the next pickup day with all fractions plus the coming days."""

    _attr_device_class = SensorDeviceClass.DATE
    _attr_translation_key = "next_pickup"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator: SchoenmackersCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_suffix}_next_pickup"

    @property
    def native_value(self) -> date | None:
        days = self.pickup_days(limit=1)
        return days[0].day if days else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        days = self.pickup_days(limit=UPCOMING_PICKUP_DAYS)
        today = self.today
        attrs: dict[str, Any] = {
            "kind": "overview",
            "municipality": self.coordinator.municipality,
            "address": self.coordinator.address,
            "upcoming": [
                {
                    "date": pickup.day.isoformat(),
                    "days_until": (pickup.day - today).days,
                    "waste": [item.as_dict() for item in pickup.items],
                }
                for pickup in days
            ],
        }
        if days:
            first = days[0]
            attrs.update(
                {
                    "days_until": (first.day - today).days,
                    "summary": join_names(first.names),
                    "waste_keys": first.keys,
                    "waste_names": first.names,
                    "icons": [item.icon for item in first.items],
                    "colors": [item.color for item in first.items],
                }
            )
        return attrs


class SchoenmackersRotationSensor(SchoenmackersEntity, SensorEntity):
    """Show which household party is currently responsible for the bins."""

    _attr_translation_key = "responsibility_rotation"
    _attr_icon = "mdi:account-switch"

    def __init__(self, coordinator: SchoenmackersCoordinator, entry: SchoenmackersConfigEntry) -> None:
        super().__init__(coordinator)
        self.entry = entry
        self._attr_unique_id = f"{coordinator.unique_suffix}_responsibility_rotation"

    def _status(self) -> dict[str, object]:
        return rotation_status(self.entry.options, self.today)

    @property
    def native_value(self) -> str:
        status = self._status()
        if not status.get("enabled"):
            return "Deaktiviert"
        if not status.get("valid"):
            return "Konfiguration prüfen"
        active_party = status.get("active_party")
        if active_party is None:
            start_date = status.get("start_date")
            if isinstance(start_date, date):
                return f"Startet am {start_date.strftime('%d.%m.%Y')}"
            return "Noch nicht gestartet"
        if status.get("is_my_turn"):
            return "Du bist zuständig"
        return f"Partei {active_party}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self._status()
        attrs: dict[str, Any] = {
            key: value
            for key, value in status.items()
            if key not in {"start_date", "next_change", "my_turn_since", "next_my_turn"}
        }
        for key in ("start_date", "next_change", "my_turn_since", "next_my_turn"):
            value = status.get(key)
            if isinstance(value, date):
                attrs[key] = value.isoformat()
        return attrs


class SchoenmackersLastCheckSensor(SchoenmackersEntity, SensorEntity):
    """When the calendar was last verified against Schönmackers."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "last_check"

    def __init__(self, coordinator: SchoenmackersCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_suffix}_last_check"

    @property
    def native_value(self) -> datetime | None:
        return self.coordinator.last_checked


class SchoenmackersSourceSensor(SchoenmackersEntity, SensorEntity):
    """Which data source fed the calendar (ICS is address-specific, PDF is not)."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "data_source"
    _attr_icon = "mdi:database-check-outline"

    def __init__(self, coordinator: SchoenmackersCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_suffix}_data_source"

    @property
    def native_value(self) -> str | None:
        return self.coordinator.source

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        events = self.coordinator.data or []
        attrs: dict[str, Any] = {
            "event_count": len(events),
            "from_cache": self.coordinator.from_cache,
            "address_specific": self.coordinator.source != "PDF",
        }
        if events:
            tz = dt_util.get_default_time_zone()
            attrs["first_event"] = event_date(events[0].start, tz).isoformat()
            attrs["last_event"] = event_date(events[-1].start, tz).isoformat()
        if self.coordinator.source_notes:
            attrs["notes"] = list(self.coordinator.source_notes)
        if self.coordinator.last_refresh_error:
            attrs["last_error"] = self.coordinator.last_refresh_error
        return attrs
