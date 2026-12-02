"""Shared application transaction and state-notification boundary."""


class ApplicationCoordinator:
    """Route all configuration and clock mutations through one boundary.

    The controller remains the authoritative in-memory state machine. This
    coordinator adds persistence and change notifications without making the
    controller depend on a filesystem or MQTT implementation.
    """

    def __init__(self, controller, store=None):
        self.controller = controller
        self.store = store
        self._listeners = []

    def subscribe(self, listener):
        self._listeners.append(listener)

    def snapshot(self):
        return self.controller.snapshot()

    def display_snapshot(self):
        return self.controller.display_snapshot()

    def _notify_if_changed(self, before):
        after = self.controller.snapshot()
        if after == before:
            return after
        for listener in tuple(self._listeners):
            # Observers such as MQTT must not be able to prevent a committed
            # local state change or stop the countdown when their transport is
            # unavailable.
            try:
                listener(after)
            except Exception:
                pass
        return after

    def _mutate(self, operation, persist=False):
        before_public = self.controller.snapshot()
        before_internal = self.controller._transaction_state()
        try:
            result = operation()
            if persist and self.store is not None:
                self.store.save(self.controller.vacation, self.controller.settings)
        except Exception:
            self.controller._restore_transaction_state(before_internal)
            raise
        self._notify_if_changed(before_public)
        return result

    def set_now(self, now):
        return self._mutate(lambda: self.controller.set_now(now))

    def set_vacation(self, vacation):
        return self._mutate(lambda: self.controller.set_vacation(vacation), persist=True)

    def clear_vacation(self):
        return self._mutate(self.controller.clear_vacation, persist=True)

    def set_settings(self, settings):
        return self._mutate(lambda: self.controller.set_settings(settings), persist=True)

    def request_action(self, action):
        return self._mutate(lambda: self.controller.request_action(action))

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
