"""Authoritative application state shared by local and MQTT adapters."""

from firmware.config import validate_settings, validate_vacation
from firmware.countdown import evaluate
from firmware.display import compose_display
from firmware.mqtt_contract import SUPPORTED_ACTIONS


class ApplicationController:
    def __init__(self, now, vacation=None, settings=None):
        self.now = now
        self.vacation = validate_vacation(vacation)
        self.settings = validate_settings(settings)
        self._target = None
        self._motion_pending = True
        self._last_error = None
        self._recompute()

    def _recompute(self):
        result = evaluate(self.vacation, self.now)
        target = result["target"]
        if self._target is None or target != self._target:
            self._motion_pending = True
        self._target = target
        self._evaluation = result

    def set_now(self, now):
        self.now = now
        self._recompute()
        return self.snapshot()

    def set_vacation(self, vacation):
        normalized = validate_vacation(vacation)
        self.vacation = normalized
        self._recompute()
        return self.snapshot()

    def clear_vacation(self):
        return self.set_vacation(None)

    def set_settings(self, settings):
        self.settings = validate_settings(settings)
        return self.snapshot()

    def request_action(self, action):
        if action not in SUPPORTED_ACTIONS:
            raise ValueError("unsupported action")
        self._motion_pending = True
        return self.snapshot()

    def take_motion_request(self):
        request = {
            "target": tuple(self._target),
            "home_all": self._motion_pending,
            "animation": self.settings["animation"],
        }
        self._motion_pending = False
        return request

    def apply_command(self, command):
        if not isinstance(command, dict):
            raise ValueError("command must be an object")
        command_type = command.get("type")
        if command_type == "set_vacation":
            return self.set_vacation(command.get("vacation"))
        if command_type == "clear_vacation":
            return self.clear_vacation()
        if command_type == "set_settings":
            return self.set_settings(command.get("settings"))
        if command_type == "action":
            return self.request_action(command.get("action"))
        raise ValueError("unsupported command")

    def snapshot(self):
        return {
            "vacation": self.vacation,
            "settings": self.settings,
            "state": self._evaluation["state"],
            "days_until_departure": self._evaluation["days_until_departure"],
            "target": list(self._target),
            "motion_pending": self._motion_pending,
            "fault": self._last_error,
        }

    def display_snapshot(self):
        return compose_display(
            self._evaluation["state"], self.vacation, self._evaluation["days_until_departure"]
        )

    def record_fault(self, message):
        """Record an adapter fault without changing the desired vacation state."""
        self._last_error = str(message)
