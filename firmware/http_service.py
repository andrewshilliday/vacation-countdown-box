"""Small nonblocking-enough HTTP service for the device Settings page."""

try:
    import ujson as json
except ImportError:  # pragma: no cover
    import json

import socket

try:
    import ubinascii as binascii
except ImportError:  # pragma: no cover
    import binascii

from firmware.artwork import BUILTIN_ARTWORKS, ArtworkError
from firmware.motion import seed_character_positions
from firmware.config import parse_manual_target
from firmware.resource_budget import memory_snapshot
from firmware.runtime_log import status as runtime_status
from firmware.update_package import install_package


class DeviceHttpService:
    MAX_REQUEST_BYTES = 512 * 1024
    def __init__(self, application, wifi_service, maintenance_store, motion, artwork_store=None, root="/web", time_provider=None, time_store=None):
        self.application = application
        self.wifi_service = wifi_service
        self.maintenance_store = maintenance_store
        self.motion = motion
        self.artwork_store = artwork_store
        self.time_provider = time_provider
        self.time_store = time_store
        self.mqtt = None
        self.display = None
        self.root = root
        self.maintenance = maintenance_store.load()["calibration"]
        self.last_action = None
        self.restart_requested = False
        self.server = socket.socket()
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("0.0.0.0", 80))
        self.server.listen(1)
        self.server.setblocking(False)

    def set_display(self, display):
        self.display = display

    def request_restart(self):
        self.restart_requested = True

    def _json(self, status, value):
        return status, "application/json", json.dumps(value).encode("utf-8")

    def _file(self, status, name, content_type):
        try:
            with open(self.root + "/" + name, "rb") as handle:
                return status, content_type, handle.read()
        except OSError:
            return self._json(404, {"error": "not found"})

    @staticmethod
    def _svg_text(value):
        return str(value or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def _display_svg(self):
        content = self.application.display_snapshot().get("content", {})
        lines = [(66, 30, 23, "NEXT DEPARTURE", "white"), (20, 105, 18, content.get("destination_label"), "black"), (20, 160, 52, content.get("destination"), "black"), (20, 220, 16, "DEPARTURE DATE", "black"), (275, 220, 16, "TIME", "black"), (570, 29, 16, content.get("status"), "white")]
        body = "".join("<text x='%d' y='%d' font-size='%d' fill='%s'>%s</text>" % (x, y, size, color, self._svg_text(text)) for x, y, size, text, color in lines if text)
        return ("<svg xmlns='http://www.w3.org/2000/svg' width='792' height='272' viewBox='0 0 792 272'><rect width='792' height='272' fill='white'/><rect width='792' height='44' fill='black'/><g font-family='sans-serif'>%s</g></svg>" % body).encode("utf-8")

    def _state(self):
        state = self.application.snapshot()
        state["motion"] = {
            "operation_state": getattr(self.motion, "operation_state", "unknown"),
            "maintenance_active": self.motion.maintenance_active,
            "available": getattr(self.motion, "available", False),
        }
        if self.mqtt is not None and hasattr(self.mqtt, "status"):
            state["mqtt"] = self.mqtt.status()
        state["runtime"] = runtime_status()
        state["runtime"]["memory"] = memory_snapshot()
        return state

    def _maintenance_state(self):
        readiness = {}
        for index in range(3):
            calibration = self.maintenance["drum_%d" % index]
            positions = calibration.get("character_positions", {})
            readiness["drum_%d" % index] = {
                "homed": self.motion.maintenance_status(index)["homed"],
                "steps_per_revolution": calibration.get("steps_per_revolution"),
                "blank_recorded": isinstance(positions.get("blank"), int),
                "positions_recorded": all(isinstance(positions.get(character), int) for character in calibration.get("character_order", ())),
            }
        return {
            "simulation": False,
            "hardware_verified": False,
            "network": self.wifi_service.status(),
            "calibration": self.maintenance,
            "calibration_session": {
                "drum_%d" % index: self.motion.maintenance_status(index)
                for index in range(3)
            },
            "motion_active": self.motion.maintenance_active,
            "operation_state": getattr(self.motion, "operation_state", "unknown"),
            "readiness": readiness,
            "last_action": self.last_action,
        }

    def _calibration_action(self, drum, action, payload):
        index = ("drum_0", "drum_1", "drum_2").index(drum)
        if action == "home":
            self.motion.queue_manual(index, "home")
        elif action == "clear_numerals":
            digits = tuple(str(value) for value in range(10))
            self.motion.clear_calibration_positions(index, digits)
            calibration = self.maintenance[drum]
            calibration["character_positions"].update({digit: None for digit in digits})
            self.maintenance_store.save_calibration(self.maintenance)
        elif action == "step":
            steps = payload.get("steps", 1)
            self.motion.queue_manual(index, "step", steps)
        elif action in ("advance_flap", "advance_half_flap"):
            self.motion.queue_manual(index, action)
        elif action == "go":
            self.motion.queue_manual(index, "go", payload.get("character"))
        elif action == "set":
            character = payload.get("character")
            calibration = self.maintenance[drum]
            position = self.motion.maintenance_status(index)["current_position"]
            if character not in calibration["character_order"] or position is None:
                raise ValueError("home the drum and select a valid character first")
            positions = calibration["character_positions"]
            if not any(isinstance(value, int) for value in positions.values()):
                seed_character_positions(calibration, character, position)
            else:
                positions[character] = position
                calibration["reference_character"] = character
            self.maintenance_store.save_calibration(self.maintenance)
        else:
            raise ValueError("unsupported calibration action")
        self.last_action = "%s %s" % (drum, action)
        return self._maintenance_state()

    def _handle(self, method, path, payload):
        if method == "GET":
            if path in ("/", "/index.html"):
                return self._file(200, "index.html", "text/html; charset=utf-8")
            if path in ("/clock", "/clock.html"):
                return self._file(200, "clock.html", "text/html; charset=utf-8")
            if path == "/settings":
                return self._file(200, "settings.html", "text/html; charset=utf-8")
            if path == "/api/state":
                return self._json(200, self._state())
            if path == "/api/network":
                status = self.wifi_service.status()
                if self.time_provider is not None and hasattr(self.time_provider, "status"):
                    status["time"] = self.time_provider.status()
                if self.time_store is not None:
                    status["manual_epoch"] = self.time_store.load()
                return self._json(200, status)
            if path == "/api/time":
                status = self.time_provider.status() if self.time_provider is not None and hasattr(self.time_provider, "status") else {}
                try:
                    current = self.time_provider.now() if self.time_provider is not None else None
                except Exception as error:
                    current = None
                    status["error"] = str(error)
                status["current"] = current
                return self._json(200, status)
            route = path.split("?", 1)[0]
            if route == "/api/epaper.svg":
                return 200, "image/svg+xml", self._display_svg()
            if route == "/api/epaper.png":
                bitmap = self.display.png() if self.display is not None and hasattr(self.display, "png") else None
                if bitmap is None:
                    return self._json(404, {"error": "no rendered display frame"})
                return 200, "image/png", bitmap
            if route == "/api/epaper.pbm":
                bitmap = self.display.pbm() if self.display is not None and hasattr(self.display, "pbm") else None
                if bitmap is None:
                    return self._json(404, {"error": "no rendered display frame"})
                return 200, "image/x-portable-bitmap", bitmap
            if path == "/api/diagnostics/log":
                try:
                    with open("/runtime.log", "rb") as handle:
                        return 200, "text/plain; charset=utf-8", handle.read()
                except OSError:
                    return 200, "text/plain; charset=utf-8", b""
            if path == "/api/maintenance":
                return self._json(200, self._maintenance_state())
            if path == "/api/display":
                return self._json(200, {"display": self.application.display_snapshot()})
            if path == "/api/artwork/catalog":
                return self._json(200, {"artwork": list(BUILTIN_ARTWORKS)})
            if path == "/api/artwork":
                return self._json(200, {"artwork": self.application_artwork_descriptor()})
            if path == "/api/simulator/clock":
                return self._json(409, {"error": "simulator clock controls are unavailable on the device"})
            return self._json(404, {"error": "not found"})
        if method == "DELETE" and path == "/api/vacation":
            return self._json(200, self.application.clear_vacation())
        if method == "POST":
            if path == "/api/restart":
                self.restart_requested = True
                return self._json(202, {"ok": True, "restarting": True})
            if path == "/api/update":
                return self._json(200, install_package(payload))
            if path.startswith("/api/actions/"):
                return self._json(200, self.application.request_action(path.rsplit("/", 1)[1]))
            parts = path.strip("/").split("/")
            if len(parts) == 5 and parts[:3] == ["api", "maintenance", "calibration"]:
                return self._json(200, self._calibration_action(parts[3], parts[4], payload))
            if path.startswith("/api/maintenance/actions/"):
                action = path.rsplit("/", 1)[1]
                if action == "position_test":
                    drums = payload.get("drums")
                    if not isinstance(drums, list):
                        raise ValueError("drums must be a list")
                    drum_indexes = []
                    for drum in drums:
                        if drum not in ("drum_0", "drum_1", "drum_2"):
                            raise ValueError("invalid drum")
                        drum_indexes.append(("drum_0", "drum_1", "drum_2").index(drum))
                    animation = (self.application.snapshot().get("settings") or {}).get("animation")
                    self.motion.queue_position_test(drum_indexes, payload.get("delay_ms", 1000), animation)
                elif action == "go_target":
                    animation = (self.application.snapshot().get("settings") or {}).get("animation")
                    self.motion.queue_target(parse_manual_target(payload.get("target")), bool(payload.get("rehome")), animation)
                elif action == "test_display":
                    if self.display is not None and hasattr(self.display, "force_refresh"):
                        self.display.force_refresh()
                    self.application.request_action("refresh_display")
                elif action not in ("home_all", "test_display", "reconcile"):
                    raise ValueError("unsupported maintenance action")
                self.last_action = action
                if action in ("home_all", "reconcile"):
                    self.application.request_action("home_and_refresh")
                return self._json(200, self._maintenance_state())
            if path == "/api/artwork":
                if self.artwork_store is None:
                    raise ValueError("artwork storage is unavailable")
                encoded = payload.get("data")
                if not isinstance(encoded, str):
                    raise ValueError("artwork data must be base64 text")
                try:
                    data = binascii.a2b_base64(encoded.encode("ascii"))
                    descriptor = self.artwork_store.save(data)
                except (ValueError, ArtworkError) as error:
                    raise ValueError(str(error))
                return self._json(200, {"artwork": descriptor})
        if method == "PUT":
            if path == "/api/vacation":
                return self._json(200, self.application.set_vacation(payload))
            if path == "/api/settings":
                result = self.application.set_settings(payload)
                self.wifi_service.set_hostname(result["settings"]["hostname"])
                return self._json(200, result)
            if path == "/api/network":
                return self._json(200, self.wifi_service.configure(payload))
            if path == "/api/time":
                if self.time_provider is None or not hasattr(self.time_provider, "set_epoch"):
                    raise ValueError("manual time is unavailable")
                epoch = payload.get("epoch")
                result = self.time_provider.set_epoch(epoch)
                if self.time_store is not None:
                    self.time_store.save(epoch)
                return self._json(200, result)
            if path == "/api/maintenance/calibration":
                self.maintenance = self.maintenance_store.save_calibration(payload)["calibration"]
                self.motion.calibration = self.maintenance
                return self._json(200, self._maintenance_state())
        return self._json(404, {"error": "not found"})

    def application_artwork_descriptor(self):
        vacation = self.application.snapshot().get("vacation")
        artwork = vacation.get("artwork") if vacation else None
        if artwork and artwork.get("kind") == "uploaded":
            return artwork
        return artwork

    def _serve(self, client):
        # Mobile browsers can split a small request across packets. A very
        # short timeout here used to fall through to bytes.index() and return
        # the misleading ``substring not found`` error.
        client.settimeout(0.5)
        data = b""
        marker = b"\r\n\r\n"
        header_end = -1
        content_length = 0
        try:
            while len(data) < self.MAX_REQUEST_BYTES:
                try:
                    chunk = client.recv(2048)
                except OSError:
                    break
                if not chunk:
                    break
                data += chunk
                marker_index = data.find(marker)
                if marker_index >= 0:
                    header_end = marker_index + len(marker)
                    headers = data[:header_end].decode("utf-8")
                    for line in headers.split("\r\n"):
                        if line.lower().startswith("content-length:"):
                            content_length = int(line.split(":", 1)[1].strip())
                    if len(data) >= header_end + content_length:
                        break
            if header_end < 0 or len(data) < header_end + content_length:
                client.close()
                return
            request_lines = data[:header_end].decode("utf-8").split("\r\n")
            method, path, _ = request_lines[0].split(" ", 2)
            body = data[header_end:]
            payload = json.loads(body.decode("utf-8")) if body else {}
            status, content_type, response = self._handle(method, path, payload)
        except Exception as error:
            status, content_type, response = self._json(400, {"error": str(error)})
        reason = "OK" if status < 400 else "Bad Request"
        try:
            client.send(b"HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % (status, reason, content_type, len(response)))
            client.send(response)
        except OSError:
            # A browser closing a request is not an appliance fault.
            pass
        finally:
            client.close()

    def poll(self, now_ms):
        try:
            client, _ = self.server.accept()
        except OSError:
            return
        self._serve(client)
        if self.restart_requested:
            self.restart_requested = False
            try:
                import machine
                machine.reset()
            except Exception:
                pass

