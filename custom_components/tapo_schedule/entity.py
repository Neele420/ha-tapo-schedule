"""Base entity: attaches to the device created by the TP-Link integration."""

from __future__ import annotations

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import TapoScheduleCoordinator


def tplink_device_entry(coordinator: TapoScheduleCoordinator) -> dr.DeviceEntry | None:
    """Return the main registry device of the coordinator's TP-Link entry."""
    registry = dr.async_get(coordinator.hass)
    devices = dr.async_entries_for_config_entry(registry, coordinator.tplink_entry.entry_id)
    main = [d for d in devices if d.via_device_id is None]
    return (main or devices or [None])[0]


class TapoScheduleEntity(CoordinatorEntity[TapoScheduleCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TapoScheduleCoordinator, key: str) -> None:
        super().__init__(coordinator)
        device_id = coordinator.device_id or coordinator.tplink_entry.unique_id or coordinator.tplink_entry.entry_id
        self._attr_unique_id = f"{device_id}_{key}"
        self._attr_translation_key = key
        # Use the TP-Link integration's own device entry; a device info with the
        # same identifiers would create a second device for this config entry.
        self.device_entry = tplink_device_entry(coordinator)
