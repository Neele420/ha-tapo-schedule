# Tapo Schedules for Home Assistant

[![Release](https://img.shields.io/github/v/release/Neele420/ha-tapo-schedule?label=release)](https://github.com/Neele420/ha-tapo-schedule/releases)
[![Tests](https://github.com/Neele420/ha-tapo-schedule/actions/workflows/tests.yml/badge.svg)](https://github.com/Neele420/ha-tapo-schedule/actions/workflows/tests.yml)
[![Hassfest](https://github.com/Neele420/ha-tapo-schedule/actions/workflows/hassfest.yml/badge.svg)](https://github.com/Neele420/ha-tapo-schedule/actions/workflows/hassfest.yml)
[![HACS](https://github.com/Neele420/ha-tapo-schedule/actions/workflows/hacs.yml/badge.svg)](https://github.com/Neele420/ha-tapo-schedule/actions/workflows/hacs.yml)
[![License: HL3](https://img.shields.io/badge/license-Hippocratic%203.0-blue)](LICENSE.md)

Shows and changes the **schedules stored on Tapo smart plugs** (tested with the P115), locally.
The schedule keeps running on the plug itself, also when Home Assistant is down.

> Unofficial project, not affiliated with TP-Link. Test version (0.x).

## How it works

Home Assistant's own **TP-Link** integration already talks to the plug locally (python-kasa, KLAP).
This integration borrows that connection and sends the schedule commands the Tapo app uses
(`get_schedule_rules`, `edit_schedule_rule`). It needs no login of its own, stores no credentials
and adds no cloud traffic. It never adds or deletes rules.

## What you get (on the existing TP-Link device)

- Sensor **Schedule**: `07:00–01:00` when the schedule is one daily on/off pair, else a short rule list;
  attributes with every rule, on/off time and light hours
- Time entities **Schedule on / Schedule off** (only for a daily on/off pair): move the times on the plug
- Actions `tapo_schedule.get_rules` (returns all rules), `tapo_schedule.set_on_off_window` (on, off)
  and `tapo_schedule.set_rule` (rule id, start, end, enable)

Every change is read back from the plug and checked; if the plug does not report the change,
the old rule is written back and the action fails.

Create the schedule once in the Tapo app (one daily "on" and one daily "off" rule, or one rule with an end time).

## Install

Marketplace / HACS → Custom repositories → this repository (Integration), install, restart,
then Settings → Devices & services → Add integration → *Tapo Schedules*.
The schedule is read every 10 minutes.

## Protocol notes

A rule as reported by the plug:

```json
{"id": "S1", "enable": true, "mode": "repeat", "week_day": 127,
 "s_type": "normal", "s_min": 420, "e_type": "none", "e_min": 0,
 "time_offset": 0, "desired_states": {"on": true}, "day": 1, "month": 1, "year": 2026}
```

`s_min`/`e_min` are minutes after midnight, `week_day` is a bit mask (bit 0 = Sunday),
`s_type`/`e_type` are `none`, `normal`, `sunrise` or `sunset`, `mode` is `once` or `repeat`.
`get_schedule_rules` takes `{"start_index": n}` and answers with `rule_list`, `sum`,
`start_index` and `schedule_rule_max_count`.

## License

[Hippocratic License 3.0](LICENSE.md) (HL3-ECO-EXTR-FFD-LAW-MIL-SV).
