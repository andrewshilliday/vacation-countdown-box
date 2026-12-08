"""Small protocol constants for the future MQTT/Home Assistant adapter."""

TOPIC_PREFIX = "vacation-countdown"
STATE_TOPIC = TOPIC_PREFIX + "/state"
AVAILABILITY_TOPIC = TOPIC_PREFIX + "/availability"
VACATION_COMMAND_TOPIC = TOPIC_PREFIX + "/command/vacation"
SETTINGS_COMMAND_TOPIC = TOPIC_PREFIX + "/command/settings"
ACTION_COMMAND_PREFIX = TOPIC_PREFIX + "/command/action/"
RESULT_TOPIC = TOPIC_PREFIX + "/result"
DISCOVERY_PREFIX = "homeassistant"
HA_STATUS_TOPIC = "homeassistant/status"

SUPPORTED_ACTIONS = ("refresh_display", "home_and_refresh", "home_all")


def state_snapshot(vacation, settings, lifecycle_state, target, fault=None):
    return {
        "vacation": vacation,
        "settings": settings,
        "state": lifecycle_state,
        "target": list(target),
        "fault": fault,
    }
