"""Pure helpers for Tapo schedule rules (no Home Assistant imports).

A Tapo device keeps its schedule as a list of rules. The app reads them with
``get_schedule_rules`` and changes them with ``add_schedule_rule``,
``edit_schedule_rule`` and ``remove_schedule_rules``. A rule looks like::

    {"id": "S1", "enable": true, "mode": "repeat", "week_day": 127,
     "s_type": "normal", "s_min": 420, "e_type": "none", "e_min": 0,
     "time_offset": 0, "desired_states": {"on": true},
     "day": 1, "month": 1, "year": 2026}

``s_min``/``e_min`` are minutes after midnight in the device's local time.
"""

from __future__ import annotations

from typing import Any

MINUTES_PER_DAY = 24 * 60
WEEKDAY_NAMES = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")


def fmt_min(minutes: int) -> str:
    """Return HH:MM for minutes after midnight."""
    minutes = int(minutes) % MINUTES_PER_DAY
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def parse_hhmm(value: str) -> int:
    """Parse 'HH:MM' or 'HH:MM:SS' into minutes after midnight."""
    parts = str(value).strip().split(":")
    if len(parts) < 2:
        raise ValueError(f"not a time: {value!r}")
    hours, minutes = int(parts[0]), int(parts[1])
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        raise ValueError(f"not a time: {value!r}")
    return hours * 60 + minutes


def weekdays(mask: int) -> list[str]:
    """Return weekday names for a week_day bit mask (bit 0 = Sunday)."""
    return [name for bit, name in enumerate(WEEKDAY_NAMES) if int(mask) & (1 << bit)]


def target_state(rule: dict[str, Any]) -> bool | None:
    """Return True/False if the rule switches on/off, None if unknown."""
    states = rule.get("desired_states") or {}
    if "on" in states:
        return bool(states["on"])
    return None


def has_end(rule: dict[str, Any]) -> bool:
    """True if the rule also acts at an end time (e_action other than none)."""
    e_type = str(rule.get("e_type", "none")).lower()
    e_action = str(rule.get("e_action", "")).lower()
    return e_type not in ("none", "") and e_action not in ("none", "") and rule.get("e_min") is not None


def describe_rule(rule: dict[str, Any]) -> str:
    """Return a short human readable description of one rule."""
    s_type = str(rule.get("s_type", "normal")).lower()
    if s_type in ("sunrise", "sunset"):
        offset = int(rule.get("time_offset", 0) or 0)
        when = s_type + (f"{offset:+d}min" if offset else "")
    else:
        when = fmt_min(rule.get("s_min", 0))
    state = target_state(rule)
    action = {True: "on", False: "off", None: "?"}[state]
    text = f"{when} {action}"
    if has_end(rule):
        text += f" until {fmt_min(rule['e_min'])}"
    if str(rule.get("mode", "repeat")).lower() == "repeat":
        mask = int(rule.get("week_day", 0) or 0)
        if mask & 0x7F != 0x7F:
            text += " (" + ",".join(weekdays(mask)) + ")"
    else:
        text += " (once)"
    if not rule.get("enable", True):
        text += " [disabled]"
    return text


def on_off_window(rules: list[dict[str, Any]]) -> tuple[int, int] | None:
    """Return (on_min, off_min) if the enabled rules form one daily on/off pair.

    Recognised shapes: one enabled daily 'on' rule plus one enabled daily
    'off' rule, or one enabled daily rule with a start ('on') and an end time.
    """
    daily = [
        r
        for r in rules
        if r.get("enable", True)
        and str(r.get("mode", "repeat")).lower() == "repeat"
        and int(r.get("week_day", 0) or 0) & 0x7F == 0x7F
        and str(r.get("s_type", "normal")).lower() == "normal"
    ]
    if len(daily) == 1:
        rule = daily[0]
        if target_state(rule) is True and has_end(rule) and str(rule.get("e_type")).lower() == "normal":
            return int(rule["s_min"]), int(rule["e_min"])
        return None
    ons = [r for r in daily if target_state(r) is True]
    offs = [r for r in daily if target_state(r) is False]
    if len(ons) == 1 and len(offs) == 1 and len(daily) == 2:
        return int(ons[0]["s_min"]), int(offs[0]["s_min"])
    return None


def summary(rules: list[dict[str, Any]]) -> str:
    """Return a compact state text for a list of rules."""
    window = on_off_window(rules)
    if window is not None:
        return f"{fmt_min(window[0])}–{fmt_min(window[1])}"
    enabled = [r for r in rules if r.get("enable", True)]
    if not rules:
        return "none"
    text = "; ".join(describe_rule(r) for r in sorted(enabled, key=lambda r: int(r.get("s_min", 0))))
    return (text or "all disabled")[:250]


def edited_rule(rule: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """Return a copy of ``rule`` with changes, keeping every other field as read.

    The device expects the full rule on ``edit_schedule_rule``; sending back
    exactly what it reported plus the change keeps unknown fields intact.
    """
    new = dict(rule)
    for key, value in changes.items():
        if value is None:
            continue
        if key in ("s_min", "e_min"):
            value = int(value)
            if not 0 <= value < MINUTES_PER_DAY:
                raise ValueError(f"{key} out of range: {value}")
        new[key] = value
    return new


def same_schedule(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> bool:
    """True if two rule lists describe the same schedule (order independent)."""
    keys = ("enable", "mode", "week_day", "s_type", "s_min", "e_type", "e_min", "time_offset", "desired_states")

    def norm(rules: list[dict[str, Any]]) -> list[tuple]:
        return sorted(
            tuple((k, str(r.get(k)).lower() if isinstance(r.get(k), str) else repr(r.get(k))) for k in keys)
            for r in rules
        )

    return norm(a) == norm(b)
