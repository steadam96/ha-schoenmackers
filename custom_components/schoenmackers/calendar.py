"""Calendar entity for all Schönmackers collection events."""

from __future__ import annotations

from datetime import date, datetime, time

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import SchoenmackersConfigEntry, SchoenmackersCoordinator
from .entity import SchoenmackersEntity


def _calendar_value(value: date | datetime) -> date | datetime:
    return value


PARALLEL_UPDATES = 0

async def async_setup_entry(
    hass: HomeAssistant, entry: SchoenmackersConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([SchoenmackersCalendar(coordinator)])


class SchoenmackersCalendar(SchoenmackersEntity, CalendarEntity):
    """Expose all waste collection events as a Home Assistant calendar."""

    _attr_name = "Abfallkalender"
    _attr_icon = "mdi:calendar-month"

    def __init__(self, coordinator: SchoenmackersCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_suffix}_calendar"

    @property
    def event(self) -> CalendarEvent | None:
        now = dt_util.now()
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
