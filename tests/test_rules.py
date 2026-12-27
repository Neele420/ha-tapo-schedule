"""Tests for the pure rule helpers."""

import importlib.util
import pathlib

_path = pathlib.Path(__file__).parents[1] / "custom_components" / "tapo_schedule" / "rules.py"
_spec = importlib.util.spec_from_file_location("rules", _path)
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)


def rule(rid, s_min, on, **kw):
    base = {"id": rid, "enable": True, "mode": "repeat", "week_day": 127, "s_type": "normal",
            "s_min": s_min, "e_type": "none", "e_min": 0, "time_offset": 0, "desired_states": {"on": on}}
    base.update(kw)
    return base


def test_time_helpers():
    assert R.fmt_min(420) == "07:00"
    assert R.fmt_min(60) == "01:00"
    assert R.parse_hhmm("13:05:00") == 785
    for bad in ("24:00", "7", "x:y"):
        try:
            R.parse_hhmm(bad)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_pair_window():
    rules = [rule("S1", 420, True), rule("S2", 60, False)]
    assert R.on_off_window(rules) == (420, 60)
    assert R.summary(rules) == "07:00–01:00"


def test_single_rule_with_end():
    rules = [rule("S1", 780, True, e_type="normal", e_min=60, e_action="off")]
    assert R.on_off_window(rules) == (780, 60)


def test_not_a_window():
    assert R.on_off_window([rule("S1", 420, True)]) is None
    assert R.on_off_window([rule("S1", 420, True), rule("S2", 60, False, week_day=62)]) is None
    assert R.on_off_window([rule("S1", 420, True), rule("S2", 60, False), rule("S3", 600, True)]) is None
    assert R.summary([]) == "none"


def test_disabled_rule_ignored():
    rules = [rule("S1", 420, True), rule("S2", 60, False), rule("S3", 600, False, enable=False)]
    assert R.on_off_window(rules) == (420, 60)


def test_describe():
    assert R.describe_rule(rule("S1", 420, True, week_day=0b0111110)) == "07:00 on (Mon,Tue,Wed,Thu,Fri)"
    assert R.describe_rule(rule("S1", 0, False, s_type="sunset", time_offset=-30)) == "sunset-30min off"


def test_edited_rule_keeps_fields():
    r = rule("S1", 420, True, extra="keep")
    new = R.edited_rule(r, s_min=430, e_min=None)
    assert new["s_min"] == 430 and new["extra"] == "keep" and r["s_min"] == 420
    try:
        R.edited_rule(r, s_min=1440)
    except ValueError:
        pass
    else:
        raise AssertionError


def test_same_schedule():
    a = [rule("S1", 420, True), rule("S2", 60, False)]
    b = [rule("S9", 60, False), rule("S8", 420, True)]
    assert R.same_schedule(a, b)
    assert not R.same_schedule(a, [rule("S1", 421, True), rule("S2", 60, False)])


def test_real_p115_rules():
    """Rules as a P115 reports them: e_type normal, but e_action none."""
    on = rule("S1", 780, True, e_type="normal", e_min=0, e_action="none")
    off = rule("S2", 60, False, e_type="normal", e_min=0, e_action="none")
    assert R.describe_rule(on) == "13:00 on"
    assert R.on_off_window([on, off]) == (780, 60)
    assert R.on_off_window([on]) is None
