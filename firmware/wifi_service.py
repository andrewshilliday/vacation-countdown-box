"""Cooperative Wi-Fi setup/reconnect service with separate credentials storage."""

try:
    import ujson as json
except ImportError:  # pragma: no cover - desktop fallback
    import json


class WifiError(ValueError):
    pass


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

    def __init__(self, adapter, credentials_store=None, retry_ms=10000):
        self.adapter = adapter
        self.credentials_store = credentials_store
        self.retry_ms = retry_ms
        self.credentials = credentials_store.load() if credentials_store else None
        self.state = "unconfigured"
        self.last_error = None
        self._retry_at = 0
        self.recovery_ap = False

    def configure(self, credentials):
        normalized = validate_credentials(credentials)
        if self.credentials_store:
            self.credentials_store.save(normalized)
        self.credentials = normalized
        self.state = "connecting"
        self._retry_at = 0
        return self.status()

    def poll(self, now_ms):
        if hasattr(self.adapter, "poll"):
            self.adapter.poll(now_ms)
        if self.adapter.isconnected():
            self.state = "connected"
            self.last_error = None
            self.recovery_ap = False
            return self.status()
        if not self.credentials:
            self.state = "unconfigured"
            if not self.recovery_ap and hasattr(self.adapter, "start_ap"):
                self.adapter.start_ap()
                self.recovery_ap = True
            return self.status()
        if self.state == "connecting" and now_ms >= self._retry_at:
            try:
                self.adapter.start_connect(self.credentials["ssid"], self.credentials["password"])
                self._retry_at = now_ms + self.retry_ms
            except Exception as error:
                self.state = "error"
                self.last_error = str(error)
                self._retry_at = now_ms + self.retry_ms
        elif self.state in ("connected", "error") and now_ms >= self._retry_at:
            self.state = "connecting"
        return self.status()

    def status(self):
        return {
            "state": self.state,
            "configured": self.credentials is not None,
            "ssid": self.credentials["ssid"] if self.credentials else None,
            "error": self.last_error,
            "recovery_ap": self.recovery_ap,
        }
