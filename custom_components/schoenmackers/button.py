"""Button to send a test reminder."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SchoenmackersConfigEntry, SchoenmackersCoordinator
from .entity import SchoenmackersEntity


PARALLEL_UPDATES = 1

async def async_setup_entry(
    hass: HomeAssistant, entry: SchoenmackersConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities([SchoenmackersTestReminderButton(coordinator)])


class SchoenmackersTestReminderButton(SchoenmackersEntity, ButtonEntity):
    """Send the next pickup as a test message to the configured targets."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "send_test_reminder"
    _attr_icon = "mdi:bell-ring-outline"

    def __init__(self, coordinator: SchoenmackersCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_suffix}_send_test_reminder"

    async def async_press(self) -> None:
        if self.coordinator.reminders is not None:
            await self.coordinator.reminders.async_send_test()
