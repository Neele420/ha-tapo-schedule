"""Tests for the short-outage handling of the coordinator (Home Assistant stubbed)."""

import asyncio
import importlib
import pathlib
import sys
import types
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).parents[1]
NOW = [datetime(2026, 12, 30, 1, 20, tzinfo=timezone.utc)]


def _stub_homeassistant():
    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator:
        def __class_getitem__(cls, _):
            return cls

        def __init__(self, hass, logger, config_entry=None, name=None, update_interval=None):
            self.hass, self.update_interval, self.data = hass, update_interval, None

    mods = {
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.config_entries": types.SimpleNamespace(ConfigEntry=object, ConfigEntryState=types.SimpleNamespace(LOADED="loaded")),
        "homeassistant.core": types.SimpleNamespace(HomeAssistant=object),
        "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.update_coordinator": types.SimpleNamespace(DataUpdateCoordinator=DataUpdateCoordinator, UpdateFailed=UpdateFailed),
        "homeassistant.util": types.ModuleType("homeassistant.util"),
        "homeassistant.util.dt": types.SimpleNamespace(utcnow=lambda: NOW[0]),
    }
    mods["homeassistant.util"].dt = mods["homeassistant.util.dt"]
    sys.modules.update(mods)
    pkg = types.ModuleType("tapo_schedule")
    pkg.__path__ = [str(ROOT / "custom_components" / "tapo_schedule")]
    sys.modules["tapo_schedule"] = pkg
    return importlib.import_module("tapo_schedule.coordinator"), UpdateFailed


C, UpdateFailed = _stub_homeassistant()
RULES = [{"id": "S1"}, {"id": "S2"}]


def make(answers):
    coord = C.TapoScheduleCoordinator(None, None, types.SimpleNamespace(title="P115"))

    async def read_rules():
        a = answers.pop(0)
        if a is None:
            raise C.TapoScheduleError("Cannot connect to host")
        return a

    coord.read_rules = read_rules
    return coord


def step(coord):
    coord.data = asyncio.run(coord._async_update_data())
    return coord.data


def failing_step(coord):
    try:
        step(coord)
    except UpdateFailed:
        return True
    return False


def test_outage_unavailable_at_once_and_retries_fast():
    coord = make([RULES, None, None, RULES])
    assert step(coord) == RULES and coord.update_interval == timedelta(minutes=10)
    assert failing_step(coord) and coord.update_interval == timedelta(minutes=1)
    assert failing_step(coord) and coord.update_interval == timedelta(minutes=1)
    assert step(coord) == RULES and coord.update_interval == timedelta(minutes=10)
    assert coord._failing_since is None


def test_no_data_yet_fails_immediately():
    coord = make([None])
    assert failing_step(coord) and coord.update_interval == timedelta(minutes=1)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
