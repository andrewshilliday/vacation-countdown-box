"""Authoritative application state shared by local and MQTT adapters."""

from firmware.config import validate_settings, validate_vacation
from firmware.countdown import evaluate
from firmware.display import compose_display
from firmware.mqtt_contract import SUPPORTED_ACTIONS


_UNSET = object()


class ApplicationController:
    def __init__(self, now, vacation=None, settings=None):
        self.now = now
        self.vacation = validate_vacation(vacation)
        self.settings = validate_settings(settings)
        self._target = None
        self._motion_pending = self.settings["home_on_startup"]
        self._home_pending = self.settings["home_on_startup"]
        self._home_established = False
        self._display_refresh_pending = False
        self._last_error = None
        self._recompute()

    def _recompute(self, vacation=_UNSET, now=_UNSET):
        """Evaluate proposed state before committing it to the controller."""
        proposed_vacation = self.vacation if vacation is _UNSET else vacation
        proposed_now = self.now if now is _UNSET else now
        result = evaluate(proposed_vacation, proposed_now)
        target = result["target"]
        if self._target is None:
            self._motion_pending = self.settings["home_on_startup"]
            self._home_pending = self.settings["home_on_startup"]
        elif target != self._target:
            self._motion_pending = True
            if not self._home_established or self.settings["home_before_update"]:
                self._motion_pending = True
                self._home_pending = True
        self.vacation = proposed_vacation
        self.now = proposed_now
        self._target = target
        self._evaluation = result

    def set_now(self, now):
        self._recompute(now=now)
        return self.snapshot()

    def set_vacation(self, vacation):
        normalized = validate_vacation(vacation)
        self._recompute(vacation=normalized)
        self._display_refresh_pending = True
        return self.snapshot()

    def clear_vacation(self):
        return self.set_vacation(None)

    def set_settings(self, settings):
        self.settings = validate_settings(settings)
        self._display_refresh_pending = True
        return self.snapshot()

    def request_action(self, action):
        if action not in SUPPORTED_ACTIONS:
            raise ValueError("unsupported action")
        self._display_refresh_pending = True
        if action in ("home_and_refresh", "home_all"):
            self._motion_pending = True
            self._home_pending = True
        return self.snapshot()

    def take_display_refresh_request(self):
        requested = self._display_refresh_pending
        self._display_refresh_pending = False
        return requested

    def _transaction_state(self):
        return {
            "now": self.now,
            "vacation": self.vacation,
            "settings": self.settings,
            "target": self._target,
            "evaluation": self._evaluation,
            "motion_pending": self._motion_pending,
            "home_pending": self._home_pending,
            "home_established": self._home_established,
            "display_refresh_pending": self._display_refresh_pending,
            "last_error": self._last_error,
        }

    def _restore_transaction_state(self, state):
        self.now = state["now"]
        self.vacation = state["vacation"]
        self.settings = state["settings"]
        self._target = state["target"]
        self._evaluation = state["evaluation"]
        self._motion_pending = state["motion_pending"]
        self._home_pending = state["home_pending"]
        self._home_established = state["home_established"]
        self._display_refresh_pending = state["display_refresh_pending"]
        self._last_error = state["last_error"]

    def requeue_motion(self):
        """Retry the latest desired target after a failed hardware request."""
        self._motion_pending = True
        self._home_pending = True
        self._home_established = False
        return self.snapshot()

    def take_motion_request(self):
        request = {
            "target": tuple(self._target),
            "home_all": self._home_pending,
            "animation": self.settings["animation"],
        }
        self._motion_pending = False
        self._home_pending = False
        self._home_established = request["home_all"]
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
            "display_refresh_pending": self._display_refresh_pending,
            "fault": self._last_error,
        }

    def display_snapshot(self):
        return compose_display(
            self._evaluation["state"],
            self.vacation,
            self._evaluation["days_until_departure"],
            self.settings,
        )

    def record_fault(self, message):
        """Record an adapter fault without changing the desired vacation state."""
        self._last_error = str(message)

    def clear_fault(self):
        """Clear a transient fault after the affected service recovers."""
        self._last_error = None
