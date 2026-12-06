"""Sensors for next Schönmackers collection dates."""

from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, WASTE_TYPES
from .coordinator import SchoenmackersCoordinator


def _event_date(value: date | datetime) -> date:
    return value.date() if isinstance(value, datetime) else value


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator: SchoenmackersCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        SchoenmackersWasteSensor(coordinator, waste_key, definition)
        for waste_key, definition in WASTE_TYPES.items()
    )


class SchoenmackersWasteSensor(CoordinatorEntity, SensorEntity):
    """Expose the next event for one waste fraction."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SchoenmackersCoordinator, waste_key: str, definition: dict) -> None:
        super().__init__(coordinator)
        self.waste_key = waste_key
        self.definition = definition
        self._attr_unique_id = f"{coordinator.unique_suffix}_{waste_key}"
        self._attr_name = definition["name"]
        self._attr_icon = definition["icon"]
        self._attr_device_class = SensorDeviceClass.DATE
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.municipality.casefold())},
            name=f"Schönmackers {coordinator.municipality}",
            manufacturer="Schönmackers Umweltdienste",
            configuration_url="https://www.schoenmackers.de/rund-um-service/muellalarm/",
        )

    @property
    def _upcoming(self):
        local_tz = ZoneInfo(self.coordinator.hass.config.time_zone)
        now = datetime.now(local_tz)
        items = [
            event for event in (self.coordinator.data or [])
            if event.waste_type == self.waste_key
            and datetime.combine(_event_date(event.start), time.min, tzinfo=local_tz) >= now.replace(hour=0, minute=0, second=0, microsecond=0)
        ]
        return items

    @property
    def available(self) -> bool:
        return super().available

    @property
    def native_value(self):
        events = self._upcoming
        return _event_date(events[0].start) if events else None

    @property
    def extra_state_attributes(self):
        events = self._upcoming
        attrs = {
            "municipality": self.coordinator.municipality,
            "waste_type": self.definition["name"],
            "waste_key": self.waste_key,
            "icon": self.definition["icon"],
            "color": self.definition["color"],
        }
        if events:
            first = _event_date(events[0].start)
            today = datetime.now(ZoneInfo(self.coordinator.hass.config.time_zone)).date()
            attrs["days_until"] = (first - today).days
            attrs["next_pickup"] = first.isoformat()
            attrs["next_summary"] = events[0].summary
            if len(events) > 1:
                attrs["following_pickup"] = _event_date(events[1].start).isoformat()
        return attrs
