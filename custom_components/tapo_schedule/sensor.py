"""Sensor that shows the schedule stored on the device."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import rules as R
from .entity import TapoScheduleEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities(ScheduleSensor(c) for c in entry.runtime_data.values())




class ScheduleSensor(TapoScheduleEntity, SensorEntity):
    """State: '07:00–01:00' for a daily on/off pair, else a short rule list."""

    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "schedule")

    @property
    def native_value(self) -> str | None:
        if self.coordinator.data is None:
            return None
        return R.summary(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        rules = self.coordinator.data or []
        window = R.on_off_window(rules)
        return {
            "rules": [R.describe_rule(r) for r in rules],
            "rule_ids": [r.get("id") for r in rules],
            "on_time": R.fmt_min(window[0]) if window else None,
            "off_time": R.fmt_min(window[1]) if window else None,
            "light_hours": round(((window[1] - window[0]) % R.MINUTES_PER_DAY) / 60, 2) if window else None,
            "rule_count": len(rules),
            "max_rules": self.coordinator.max_count,
        }
