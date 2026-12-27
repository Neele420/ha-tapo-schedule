"""Tapo Schedules: read and change the on-device schedules of Tapo plugs.

Uses the devices that Home Assistant's TP-Link integration already connected;
all traffic stays in the local network.
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from . import rules as R
from .const import DOMAIN, SERVICE_GET_RULES, SERVICE_SET_RULE, SERVICE_SET_WINDOW, TPLINK_DOMAIN
from .coordinator import TapoScheduleCoordinator, TapoScheduleError, tplink_device

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR, Platform.TIME]

type TapoScheduleConfigEntry = ConfigEntry[dict[str, TapoScheduleCoordinator]]


def _coordinators(hass: HomeAssistant) -> dict[str, TapoScheduleCoordinator]:
    found: dict[str, TapoScheduleCoordinator] = {}
    for entry in hass.config_entries.async_entries(DOMAIN):
        found.update(getattr(entry, "runtime_data", None) or {})
    return found


def _coordinator_for(hass: HomeAssistant, device_id: str) -> TapoScheduleCoordinator:
    """Map a Home Assistant device id to its coordinator."""
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        raise HomeAssistantError(f"unknown device {device_id}")
    for coordinator in _coordinators(hass).values():
        if coordinator.tplink_entry.entry_id in device.config_entries:
            return coordinator
    raise HomeAssistantError("this device has no Tapo schedule")


async def async_setup_entry(hass: HomeAssistant, entry: TapoScheduleConfigEntry) -> bool:
    coordinators: dict[str, TapoScheduleCoordinator] = {}
    for tplink_entry in hass.config_entries.async_entries(TPLINK_DOMAIN):
        if tplink_device(tplink_entry) is None:
            continue
        coordinator = TapoScheduleCoordinator(hass, entry, tplink_entry)
        await coordinator.async_config_entry_first_refresh()
        coordinators[tplink_entry.entry_id] = coordinator
    entry.runtime_data = coordinators
    _remove_own_devices(hass, entry)
    _LOGGER.info("Tapo schedules found on %d device(s)", len(coordinators))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _register_services(hass)
    return True


def _remove_own_devices(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Drop devices that only this entry created (version 0.1.0 made duplicates)."""
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if device.config_entries == {entry.entry_id}:
            registry.async_update_device(device.id, remove_config_entry_id=entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: TapoScheduleConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_GET_RULES):
        return

    async def get_rules(call: ServiceCall) -> ServiceResponse:
        coordinator = _coordinator_for(hass, call.data["device_id"])
        try:
            rules = await coordinator.read_rules()
        except TapoScheduleError as err:
            raise HomeAssistantError(str(err)) from err
        coordinator.async_set_updated_data(rules)
        return {
            "rules": rules,
            "summary": R.summary(rules),
            "described": [R.describe_rule(r) for r in rules],
            "max_count": coordinator.max_count,
        }

    async def set_rule(call: ServiceCall) -> None:
        coordinator = _coordinator_for(hass, call.data["device_id"])
        changes: dict[str, Any] = {}
        if "start" in call.data:
            changes["s_min"] = R.parse_hhmm(call.data["start"])
        if "end" in call.data:
            changes["e_min"] = R.parse_hhmm(call.data["end"])
        if "enable" in call.data:
            changes["enable"] = call.data["enable"]
        if not changes:
            raise HomeAssistantError("nothing to change")
        try:
            await coordinator.edit_rule(call.data["rule_id"], **changes)
        except (TapoScheduleError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err

    async def set_window(call: ServiceCall) -> None:
        coordinator = _coordinator_for(hass, call.data["device_id"])
        try:
            await coordinator.set_window(R.parse_hhmm(call.data["on"]), R.parse_hhmm(call.data["off"]))
        except (TapoScheduleError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_RULES,
        get_rules,
        schema=vol.Schema({vol.Required("device_id"): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_RULE,
        set_rule,
        schema=vol.Schema(
            {
                vol.Required("device_id"): cv.string,
                vol.Required("rule_id"): cv.string,
                vol.Optional("start"): cv.string,
                vol.Optional("end"): cv.string,
                vol.Optional("enable"): cv.boolean,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_WINDOW,
        set_window,
        schema=vol.Schema(
            {vol.Required("device_id"): cv.string, vol.Required("on"): cv.string, vol.Required("off"): cv.string}
        ),
    )
