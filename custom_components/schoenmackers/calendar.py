"""Calendar entity for all Schönmackers collection events."""

from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SchoenmackersCoordinator


def _calendar_value(value: date | datetime) -> date | datetime:
    return value


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    coordinator: SchoenmackersCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SchoenmackersCalendar(coordinator)])


class SchoenmackersCalendar(CoordinatorEntity, CalendarEntity):
    """Expose all waste collection events as a Home Assistant calendar."""

    _attr_has_entity_name = True
    _attr_name = "Abfallkalender"
    _attr_icon = "mdi:calendar-month"

    def __init__(self, coordinator: SchoenmackersCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_suffix}_calendar"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.municipality.casefold())},
            name=f"Schönmackers {coordinator.municipality}",
            manufacturer="Schönmackers Umweltdienste",
            configuration_url="https://www.schoenmackers.de/rund-um-service/muellalarm/",
        )

    @property
    def event(self) -> CalendarEvent | None:
        now = datetime.now(ZoneInfo(self.coordinator.hass.config.time_zone))
        upcoming = []
        for item in self.coordinator.data or []:
            start = item.start if isinstance(item.start, datetime) else datetime.combine(item.start, time.min, tzinfo=now.tzinfo)
            end = item.end if isinstance(item.end, datetime) else datetime.combine(item.end, time.min, tzinfo=now.tzinfo)
            if start <= now < end:
                selected = item
                break
            if end > now:
                upcoming.append(item)
        else:
            selected = upcoming[0] if upcoming else None

        if selected is None:
            return None
        return CalendarEvent(
            start=_calendar_value(selected.start),
            end=_calendar_value(selected.end),
            summary=selected.summary,
            description=selected.description or None,
            uid=selected.uid,
        )

    async def async_get_events(self, hass, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        results = []
        for item in self.coordinator.data or []:
            start = item.start if isinstance(item.start, datetime) else datetime.combine(item.start, time.min, tzinfo=start_date.tzinfo)
            end = item.end if isinstance(item.end, datetime) else datetime.combine(item.end, time.min, tzinfo=end_date.tzinfo)
            if start < end_date and end > start_date:
                results.append(
                    CalendarEvent(
                        start=_calendar_value(item.start),
                        end=_calendar_value(item.end),
                        summary=item.summary,
                        description=item.description or None,
                        uid=item.uid,
                    )
                )
        return results
