"""Coordinator that reads and writes the schedule rules of one Tapo device.

The device connection belongs to Home Assistant's own TP-Link integration;
this integration only borrows its device object to send the extra
schedule commands. No credentials are stored here.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, NoReturn

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import rules as R
from .const import DOMAIN, PAGE_LIMIT, RETRY_INTERVAL_MIN, SCAN_INTERVAL_MIN

_LOGGER = logging.getLogger(__name__)


class TapoScheduleError(Exception):
    """Raised when a schedule command fails or cannot be verified."""


def tplink_device(entry: ConfigEntry) -> Any | None:
    """Return the python-kasa device of a loaded TP-Link entry, or None."""
    if entry.state is not ConfigEntryState.LOADED:
        return None
    data = getattr(entry, "runtime_data", None)
    coordinator = getattr(data, "parent_coordinator", None)
    device = getattr(coordinator, "device", None)
    if device is None or not hasattr(device, "protocol"):
        return None
    components = getattr(device, "_components", None) or {}
    if "schedule" not in components:
        return None
    return device


class TapoScheduleCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Polls the schedule of one device; all writes go through here."""

    def __init__(self, hass: HomeAssistant, own_entry: ConfigEntry, tplink_entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=own_entry,
            name=f"{DOMAIN} {tplink_entry.title}",
            update_interval=timedelta(minutes=SCAN_INTERVAL_MIN),
        )
        self.tplink_entry = tplink_entry
        self.max_count: int | None = None
        self._write_lock = asyncio.Lock()
        self._failing_since: datetime | None = None

    @property
    def device(self) -> Any:
        device = tplink_device(self.tplink_entry)
        if device is None:
            raise TapoScheduleError(f"TP-Link device '{self.tplink_entry.title}' is not available")
        return device

    @property
    def device_id(self) -> str | None:
        device = tplink_device(self.tplink_entry)
        return getattr(device, "device_id", None) if device else None

    async def _query(self, method: str, params: dict[str, Any] | None) -> Any:
        device = self.device
        try:
            resp = await device.protocol.query({method: params})
        except Exception as err:  # python-kasa raises its own exception types
            raise TapoScheduleError(f"{method} failed: {err}") from err
        if isinstance(resp, dict) and method in resp:
            return resp[method]
        return resp

    async def read_rules(self) -> list[dict[str, Any]]:
        """Read every rule, following the device's pagination."""
        found: list[dict[str, Any]] = []
        start = 0
        for _ in range(PAGE_LIMIT):
            page = await self._query("get_schedule_rules", {"start_index": start})
            if not isinstance(page, dict):
                raise TapoScheduleError(f"unexpected answer: {page!r}")
            batch = page.get("rule_list") or []
            found.extend(batch)
            self.max_count = page.get("schedule_rule_max_count", self.max_count)
            total = int(page.get("sum", len(found)) or 0)
            if not batch or len(found) >= total:
                break
            start = len(found)
        return found

    async def _async_update_data(self) -> list[dict[str, Any]]:
        try:
            rules = await self.read_rules()
        except TapoScheduleError as err:
            self._handle_failure(err)
        if self._failing_since is not None:
            _LOGGER.info("Schedule of %s readable again", self.tplink_entry.title)
        self._failing_since = None
        self.update_interval = timedelta(minutes=SCAN_INTERVAL_MIN)
        return rules

    def _handle_failure(self, err: TapoScheduleError) -> NoReturn:
        """A failed read shows the schedule as unavailable right away.

        Meanwhile we ask again every minute instead of waiting for the next
        regular poll, so the schedule is back soon after the plug is (e.g.
        after it was re-plugged and restarted).
        """
        if self._failing_since is None:
            self._failing_since = dt_util.utcnow()
        self.update_interval = timedelta(minutes=RETRY_INTERVAL_MIN)
        raise UpdateFailed(str(err)) from err

    async def edit_rule(self, rule_id: str, **changes: Any) -> list[dict[str, Any]]:
        """Change one rule and verify the change by reading the schedule back."""
        async with self._write_lock:
            current = await self.read_rules()
            rule = next((r for r in current if r.get("id") == rule_id), None)
            if rule is None:
                raise TapoScheduleError(f"rule {rule_id} not found")
            new = R.edited_rule(rule, **changes)
            if new == rule:
                return current
            _LOGGER.info("Editing schedule rule %s on %s: %s", rule_id, self.tplink_entry.title, changes)
            await self._query("edit_schedule_rule", new)
            after = await self.read_rules()
            check = next((r for r in after if r.get("id") == rule_id), None)
            if check is None or any(check.get(k) != v for k, v in changes.items() if v is not None):
                # try to put the old rule back before reporting the problem
                try:
                    await self._query("edit_schedule_rule", rule)
                except TapoScheduleError:
                    _LOGGER.exception("Could not restore rule %s", rule_id)
                raise TapoScheduleError(f"rule {rule_id} did not change as requested: {check}")
            self.async_set_updated_data(after)
            return after

    async def set_window(self, on_min: int, off_min: int) -> list[dict[str, Any]]:
        """Set a daily on/off window on a device whose schedule already is one."""
        rules = self.data if self.data is not None else await self.read_rules()
        daily = [
            r
            for r in rules
            if r.get("enable", True)
            and str(r.get("mode", "repeat")).lower() == "repeat"
            and int(r.get("week_day", 0) or 0) & 0x7F == 0x7F
        ]
        window = R.on_off_window(rules)
        if window is None:
            raise TapoScheduleError(
                "the schedule is not a single daily on/off pair; change it in the app or use set_rule"
            )
        if window == (on_min, off_min):
            return rules
        if len(daily) == 1:
            return await self.edit_rule(daily[0]["id"], s_min=on_min, e_min=off_min)
        on_rule = next(r for r in daily if R.target_state(r) is True)
        off_rule = next(r for r in daily if R.target_state(r) is False)
        result = await self.edit_rule(on_rule["id"], s_min=on_min)
        if off_rule.get("s_min") != off_min:
            result = await self.edit_rule(off_rule["id"], s_min=off_min)
        return result
