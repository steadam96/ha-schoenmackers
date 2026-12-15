"""Binary sensors: is there a pickup today / tomorrow?"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SchoenmackersConfigEntry, SchoenmackersCoordinator
from .entity import SchoenmackersEntity
from .schedule import items_on, join_names


PARALLEL_UPDATES = 0

async def async_setup_entry(
    hass: HomeAssistant, entry: SchoenmackersConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [
            SchoenmackersPickupBinarySensor(coordinator, "pickup_today", 0, "mdi:trash-can"),
            SchoenmackersPickupBinarySensor(coordinator, "pickup_tomorrow", 1, "mdi:calendar-arrow-right"),
        ]
    )


class SchoenmackersPickupBinarySensor(SchoenmackersEntity, BinarySensorEntity):
    """On if any fraction is collected ``offset`` days from today."""

    def __init__(
        self, coordinator: SchoenmackersCoordinator, key: str, offset: int, icon: str
    ) -> None:
        super().__init__(coordinator)
        self._offset = offset
        self._attr_unique_id = f"{coordinator.unique_suffix}_{key}"
        self._attr_translation_key = key
        self._attr_icon = icon

    def _items(self):
        target = self.today + timedelta(days=self._offset)
        return items_on(self.pickup_days(limit=self._offset + 1), target)

    @property
    def is_on(self) -> bool:
        return bool(self._items())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self._items()
        return {
            "waste_keys": [item.key for item in items],
            "waste_names": [item.name for item in items],
            "summary": join_names([item.name for item in items]),
        }
