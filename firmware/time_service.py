"""Validated local-time boundary for the application controller."""

from firmware.date_math import parse_date, parse_time


class TimeUnavailable(RuntimeError):
    pass


class TimeService:
    """Adapt an NTP/platform clock that already supplies local wall time.

    Timezone conversion belongs in the platform provider. This class ensures
    the controller never receives an unvalidated or stale-looking value.
    """

    def __init__(self, read_local, is_valid=lambda: True, provider=None):
        self.read_local = read_local
        self.is_valid = is_valid
        self.provider = provider

    def poll(self, now_ms):
        """Forward cooperative synchronization to the underlying provider."""
        provider = self.provider or getattr(self.read_local, "__self__", None)
        if provider is not None and hasattr(provider, "poll"):
            provider.poll(now_ms)

    def now(self):
        if not self.is_valid():
            raise TimeUnavailable("valid network time is unavailable")
        value = self.read_local()
        if not isinstance(value, dict):
            raise TimeUnavailable("clock did not return a date/time object")
        try:
            parse_date(value.get("date", ""))
            parse_time(value.get("time", ""))
        except (TypeError, ValueError) as error:
            raise TimeUnavailable("clock returned invalid local time: " + str(error))
        return {"date": value["date"], "time": value["time"]}

    def status(self):
        """Expose provider diagnostics without coupling the runtime to NTP."""
        provider = self.provider or getattr(self.read_local, "__self__", None)
        if provider is not None and hasattr(provider, "status"):
            return provider.status()
        return {"valid": bool(self.is_valid()), "last_error": None}
