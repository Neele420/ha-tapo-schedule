"""Constants for Tapo Schedules."""

DOMAIN = "tapo_schedule"
TPLINK_DOMAIN = "tplink"
SCAN_INTERVAL_MIN = 10
RETRY_INTERVAL_MIN = 1  # after a failed read, ask again every minute
PAGE_LIMIT = 20  # safety stop for pagination

SERVICE_GET_RULES = "get_rules"
SERVICE_SET_RULE = "set_rule"
SERVICE_SET_WINDOW = "set_on_off_window"
