"""Cooperative Wi-Fi setup/reconnect service with separate credentials storage."""

try:
    import ujson as json
except ImportError:  # pragma: no cover - desktop fallback
    import json


class WifiError(ValueError):
    pass


RECOVERY_AP_SSID = "vacation-countdown-setup"
RECOVERY_AP_URL = "http://192.168.4.1/settings"


def validate_credentials(value):
    if not isinstance(value, dict):
        raise WifiError("Wi-Fi credentials must be an object")
    ssid = value.get("ssid")
    password = value.get("password", "")
    if not isinstance(ssid, str) or not ssid or len(ssid) > 32:
        raise WifiError("SSID must be 1 to 32 characters")
    if not isinstance(password, str) or len(password) > 63:
        raise WifiError("Wi-Fi password must be at most 63 characters")
    return {"ssid": ssid, "password": password}


class WifiCredentialsStore:
    """Persist credentials separately; never include them in state snapshots."""

    def __init__(self, path):
        self.path = path

    def load(self):
        try:
            with open(self.path, "r") as handle:
                return validate_credentials(json.loads(handle.read()))
        except OSError:
            return None

    def save(self, credentials):
        normalized = validate_credentials(credentials)
        temporary = self.path + ".tmp"
        with open(temporary, "w") as handle:
            handle.write(json.dumps(normalized))
        try:
            import os
            if hasattr(os, "replace"):
                os.replace(temporary, self.path)
            else:
                try:
                    os.remove(self.path)
                except OSError:
                    pass
                os.rename(temporary, self.path)
        except OSError as error:
            raise WifiError("Wi-Fi credentials could not be saved: " + str(error))
        return {"ssid": normalized["ssid"]}


class WifiService:
    """Drive an injected station adapter without blocking the main loop.

    The adapter must expose ``isconnected()``, ``start_connect(ssid, password)``
    and optionally ``poll()``. The actual ESP32 WLAN calls belong in that
    adapter and will be verified against the board's MicroPython build.
    """

    def __init__(self, adapter, credentials_store=None, retry_ms=10000, failure_threshold=3):
        self.adapter = adapter
        self.credentials_store = credentials_store
        self.retry_ms = retry_ms
        self.failure_threshold = max(1, int(failure_threshold))
        self.credentials = credentials_store.load() if credentials_store else None
        # Stored credentials mean the device is configured and should attempt
        # station connection immediately after a restart.
        self.state = "connecting" if self.credentials else "unconfigured"
        self.last_error = None
        self._retry_at = 0
        self._attempt_in_flight = False
        self._failed_attempts = 0
        self.recovery_ap = False

    def configure(self, credentials):
        normalized = validate_credentials(credentials)
        if self.credentials_store:
            self.credentials_store.save(normalized)
        self.credentials = normalized
        self.state = "connecting"
        self._retry_at = 0
        self._attempt_in_flight = False
        self._failed_attempts = 0
        self.last_error = None
        self.recovery_ap = False
        return self.status()

    def set_hostname(self, hostname):
        if hasattr(self.adapter, "set_hostname"):
            self.adapter.set_hostname(hostname)

    def _start_recovery_ap(self):
        if self.recovery_ap or not hasattr(self.adapter, "start_ap"):
            self._retry_at = 0
            return
        try:
            self.adapter.start_ap()
            self.recovery_ap = True
            self.state = "recovery"
            self._attempt_in_flight = False
            self._retry_at = 0
        except Exception as error:
            self.last_error = str(error)
            self._retry_at = 0

    def _record_failed_attempt(self, now_ms, error=None):
        self._attempt_in_flight = False
        self._failed_attempts += 1
        if error is not None:
            self.last_error = str(error)
        self.state = "error"
        if self._failed_attempts >= self.failure_threshold:
            self._start_recovery_ap()
        else:
            self._retry_at = now_ms + self.retry_ms

    def poll(self, now_ms):
        if hasattr(self.adapter, "poll"):
            self.adapter.poll(now_ms)
        if self.adapter.isconnected():
            self.state = "connected"
            self.last_error = None
            self.recovery_ap = False
            self._attempt_in_flight = False
            self._failed_attempts = 0
            return self.status()
        if not self.credentials:
            self.state = "unconfigured"
            self._start_recovery_ap()
            return self.status()

        # A connected station can drop later; transition back into the same
        # retry path used during startup, but preserve recovery mode once the
        # credentials have failed enough times to require setup.
        if self.state == "connected":
            self.state = "connecting"
        if self.state == "recovery":
            return self.status()
        if self.state not in ("connecting", "error"):
            self.state = "connecting"

        # A call to start_connect is considered unsuccessful if the adapter is
        # still disconnected when its retry window expires. This covers wrong
        # credentials and missing networks whose adapter does not raise.
        if self._attempt_in_flight:
            if now_ms < self._retry_at:
                return self.status()
            self._record_failed_attempt(now_ms)
            if self.state == "recovery":
                return self.status()

        if now_ms < self._retry_at:
            return self.status()

        try:
            self.adapter.start_connect(self.credentials["ssid"], self.credentials["password"])
            self._attempt_in_flight = True
            self._retry_at = now_ms + self.retry_ms
        except Exception as error:
            self._record_failed_attempt(now_ms, error)
        return self.status()

    def isconnected(self):
        """Expose the adapter connection state to time synchronization."""
        return bool(self.adapter.isconnected())

    def status(self):
        ip = None
        rssi = None
        if self.adapter.isconnected() and hasattr(self.adapter, "ifconfig"):
            try:
                ip = self.adapter.ifconfig()[0]
            except Exception:
                ip = None
        if self.adapter.isconnected() and hasattr(self.adapter, "rssi"):
            try:
                rssi = self.adapter.rssi()
            except Exception:
                rssi = None
        return {
            "state": self.state,
            "configured": self.credentials is not None,
            "ssid": self.credentials["ssid"] if self.credentials else None,
            "error": self.last_error,
            "recovery_ap": self.recovery_ap,
            "recovery_ssid": RECOVERY_AP_SSID if self.recovery_ap else None,
            "recovery_url": RECOVERY_AP_URL if self.recovery_ap else None,
            "ip": ip,
            "hostname": getattr(self.adapter, "hostname", None),
            "rssi": rssi,
        }
