"""Desktop-only local API/dashboard for exercising the authoritative controller."""

import json
import base64
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from firmware.app import ApplicationController
from firmware.application import ApplicationCoordinator
from firmware.artwork import ArtworkError, ArtworkStore, pbm_to_svg
from firmware.config import ValidationError
from firmware.storage import ConfigurationStore, MaintenanceStore, StorageError, load_controller
from firmware.wifi_service import WifiCredentialsStore, WifiService

ROOT = Path(__file__).resolve().parents[1]


class _SimulatedWifiAdapter:
    def __init__(self):
        self.connected = False

    def start_connect(self, ssid, password):
        self.connected = True

    def isconnected(self):
        return self.connected

    def poll(self, now_ms):
        return None


def current_local_now():
    current = datetime.now()
    return {"date": current.strftime("%Y-%m-%d"), "time": current.strftime("%H:%M")}


class ApiHandler(BaseHTTPRequestHandler):
    controller = None
    application = None
    store = None
    maintenance_store = None
    maintenance = None
    artwork_store = None
    network_service = None
    clock_override = None

    def _send(self, status, payload, content_type="application/json"):
        if isinstance(payload, bytes):
            body = payload
        elif isinstance(payload, str):
            body = payload.encode("utf-8")
        else:
            body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 65536:
            raise ValueError("request is too large")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, (ROOT / "web" / "index.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path in ("/clock", "/clock.html"):
            self._send(200, (ROOT / "web" / "clock.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path.startswith("/assets/fonts/"):
            font = ROOT / "assets" / "fonts" / self.path.rsplit("/", 1)[1]
            if font.is_file() and font.parent == ROOT / "assets" / "fonts":
                self._send(200, font.read_bytes(), "font/ttf")
            else:
                self._send(404, {"error": "not found"})
        elif self.path == "/api/state":
            self.application.set_now(self.clock_override or current_local_now())
            self._send(200, self.controller.snapshot())
        elif self.path == "/api/display":
            self.application.set_now(self.clock_override or current_local_now())
            self._send(200, {"display": self.controller.display_snapshot(), "target": list(self.controller._target)})
        elif self.path == "/api/artwork":
            self._send(200, {"artwork": self.artwork_store.descriptor() if self.artwork_store else None})
        elif self.path == "/api/artwork/preview":
            data = self.artwork_store.load() if self.artwork_store else None
            if data is None:
                self._send(404, {"error": "no artwork uploaded"})
            else:
                self._send(200, pbm_to_svg(data), "image/svg+xml")
        elif self.path == "/api/network":
            self._send(200, self.network_service.status())
        elif self.path == "/api/simulator/clock":
            self._send(200, {"override": self.clock_override, "current": current_local_now()})
        elif self.path in ("/settings", "/maintenance"):
            self._send(200, (ROOT / "web" / "maintenance.html").read_text(encoding="utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/maintenance":
            self._send(200, self.maintenance)
        else:
            self._send(404, {"error": "not found"})

    def do_DELETE(self):
        if self.path == "/api/vacation":
            try:
                result = self.application.clear_vacation()
            except (ValueError, StorageError) as error:
                self._send(500, {"error": str(error)})
                return
            self._send(200, result)
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/api/artwork":
            try:
                payload = self._read_json()
                data = base64.b64decode(payload["data"], validate=True)
                descriptor = self.artwork_store.save(data)
                vacation = self.controller.vacation
                if vacation is not None:
                    updated = dict(vacation)
                    updated["artwork"] = descriptor
                    self.application.set_vacation(updated)
                self._send(200, {"artwork": descriptor, "state": self.controller.snapshot()})
            except (KeyError, TypeError, ValueError, ArtworkError, StorageError) as error:
                self._send(400, {"error": str(error)})
            return
        if self.path.startswith("/api/maintenance/actions/"):
            action = self.path.rsplit("/", 1)[1]
            if action not in ("home_all", "test_display", "reconcile"):
                self._send(400, {"error": "unsupported maintenance action"})
                return
            self.maintenance["last_action"] = action + " (simulated)"
            self._send(200, self.maintenance)
            return
        if not self.path.startswith("/api/actions/"):
            self._send(404, {"error": "not found"})
            return
        try:
            action = self.path.rsplit("/", 1)[1]
            self._send(200, self.application.request_action(action))
        except ValueError as error:
            self._send(400, {"error": str(error)})

    def do_PUT(self):
        if self.path == "/api/network":
            try:
                self.network_service.configure(self._read_json())
                status = self.network_service.poll(0)
                self._send(200, status)
            except (ValueError, KeyError, TypeError) as error:
                self._send(400, {"error": str(error)})
            return
        if self.path == "/api/simulator/clock":
            try:
                payload = self._read_json()
                if payload.get("mode") == "live":
                    self.clock_override = None
                else:
                    self.clock_override = {"date": payload["date"], "time": payload["time"]}
                self._send(200, {"override": self.clock_override, "current": current_local_now()})
            except (ValueError, KeyError, TypeError) as error:
                self._send(400, {"error": str(error)})
            return
        if self.path == "/api/maintenance/calibration":
            try:
                result = self.maintenance_store.save_calibration(self._read_json())
                self.maintenance["calibration"] = result["calibration"]
                self._send(200, self.maintenance)
            except (ValueError, StorageError) as error:
                self._send(400, {"error": str(error)})
            return
        try:
            payload = self._read_json()
            if self.path == "/api/vacation":
                result = self.application.set_vacation(payload)
            elif self.path == "/api/settings":
                result = self.application.set_settings(payload)
            else:
                self._send(404, {"error": "not found"})
                return
            self._send(200, result)
        except (ValueError, ValidationError, KeyError, StorageError) as error:
            self._send(400, {"error": str(error)})

    def log_message(self, *_args):
        return


def create_server(controller, host="127.0.0.1", port=8000, store=None, maintenance_store=None, artwork_store=None, network_service=None, application=None):
    ApiHandler.controller = controller
    ApiHandler.application = application or ApplicationCoordinator(controller, store)
    ApiHandler.store = store
    ApiHandler.maintenance_store = maintenance_store
    ApiHandler.artwork_store = artwork_store
    ApiHandler.network_service = network_service
    ApiHandler.clock_override = None
    ApiHandler.maintenance = {
        "simulation": True,
        "hardware_verified": False,
        "network": {"wifi": "simulated", "time": "local simulator clock", "mqtt": "not connected"},
        "calibration": maintenance_store.load()["calibration"],
        "last_action": None,
    }
    return ThreadingHTTPServer((host, port), ApiHandler)


def main():
    store = ConfigurationStore(str(ROOT / "simulator" / "config.json"))
    maintenance_store = MaintenanceStore(str(ROOT / "simulator" / "maintenance.json"))
    artwork_store = ArtworkStore(str(ROOT / "simulator" / "artwork.pbm"))
    network_service = WifiService(_SimulatedWifiAdapter(), WifiCredentialsStore(str(ROOT / "simulator" / "wifi.json")))
    controller = load_controller(store, current_local_now())
    application = ApplicationCoordinator(controller, store)
    server = create_server(controller, store=store, maintenance_store=maintenance_store, artwork_store=artwork_store, network_service=network_service, application=application)
    print("Vacation Countdown simulator: http://%s:%s" % server.server_address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
