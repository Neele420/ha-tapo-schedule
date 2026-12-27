"""Time entities to move the daily on/off window stored on the device."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import rules as R
from .coordinator import TapoScheduleError
from .entity import TapoScheduleEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    entities = []
    for coordinator in entry.runtime_data.values():
        entities.append(WindowTime(coordinator, "on_time", 0))
        entities.append(WindowTime(coordinator, "off_time", 1))
    async_add_entities(entities)


class WindowTime(TapoScheduleEntity, TimeEntity):
    """Available only while the schedule is one daily on/off pair."""

    def __init__(self, coordinator, key: str, index: int) -> None:
        super().__init__(coordinator, key)
        self._index = index
        self._attr_icon = "mdi:clock-start" if index == 0 else "mdi:clock-end"

    @property
    def _window(self) -> tuple[int, int] | None:
        return R.on_off_window(self.coordinator.data or [])

    @property
    def available(self) -> bool:
        return super().available and self._window is not None

    @property
    def native_value(self) -> time | None:
        window = self._window
        if window is None:
            return None
        minutes = window[self._index]
        return time(minutes // 60, minutes % 60)

    async def async_set_value(self, value: time) -> None:
        window = self._window
        if window is None:
            raise HomeAssistantError("the schedule is not a single daily on/off pair")
        new = list(window)
        new[self._index] = value.hour * 60 + value.minute
        try:
            await self.coordinator.set_window(new[0], new[1])
        except TapoScheduleError as err:
            raise HomeAssistantError(str(err)) from err
