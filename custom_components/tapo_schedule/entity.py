"""Base entity: attaches to the device created by the TP-Link integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import TPLINK_DOMAIN
from .coordinator import TapoScheduleCoordinator


class TapoScheduleEntity(CoordinatorEntity[TapoScheduleCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TapoScheduleCoordinator, key: str) -> None:
        super().__init__(coordinator)
        device_id = coordinator.device_id or coordinator.tplink_entry.unique_id or coordinator.tplink_entry.entry_id
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(TPLINK_DOMAIN, str(device_id))})
