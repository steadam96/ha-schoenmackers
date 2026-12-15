"""Shared base entity."""

from __future__ import annotations

from datetime import date

from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .coordinator import SchoenmackersCoordinator
from .schedule import PickupDay, build_pickup_days


class SchoenmackersEntity(CoordinatorEntity[SchoenmackersCoordinator]):
    """Base class: one device per address, helpers for date-dependent state."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SchoenmackersCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = coordinator.device_info

    @property
    def today(self) -> date:
        return dt_util.now().date()

    def pickup_days(self, limit: int | None = None) -> list[PickupDay]:
        """Pickup days from today on, evaluated at call time (never stale)."""
        return build_pickup_days(
            self.coordinator.data or [],
            self.today,
            dt_util.get_default_time_zone(),
            limit=limit,
        )
