"""Transport-neutral MQTT/Home Assistant adapter.

The actual MQTT client is intentionally supplied by the platform layer.  This
keeps the application and its desktop tests independent of a broker library.
"""

try:
    import ujson as json
except ImportError:  # pragma: no cover - exercised by MicroPython instead
    import json

from firmware.mqtt_contract import (
    ACTION_COMMAND_PREFIX,
    AVAILABILITY_TOPIC,
    DISCOVERY_PREFIX,
    HA_STATUS_TOPIC,
    RESULT_TOPIC,
    SETTINGS_COMMAND_TOPIC,
    STATE_TOPIC,
    TOPIC_PREFIX,
    VACATION_COMMAND_TOPIC,
)


class MqttService:
    """Adapt MQTT messages to the authoritative application controller.

    ``transport`` needs only ``subscribe(topic)`` and ``publish(topic,
    payload, retain=False)``.  A platform MQTT callback can call
    :meth:`handle_message` directly.
    """

    def __init__(self, controller, transport, application=None, diagnostics=None):
        self.controller = controller
        self.transport = transport
        self.application = application or controller
        self.diagnostics = diagnostics
        self.last_error = None
        self._started = False
        self._connected = False
        self._next_connect_ms = 0
        self._connect_job = None
        self._last_diagnostics = None
        self.restart_callback = None
        self._subscribed_to_changes = hasattr(self.application, "subscribe")
        if self._subscribed_to_changes:
            self.application.subscribe(self._on_application_change)

    def _on_application_change(self, snapshot):
        self.publish_state(snapshot)

    def start(self):
        if hasattr(self.transport, "connect"):
            self._started = True
            self._next_connect_ms = 5000
            return
        self._subscribe_and_publish()

    def _subscribe_and_publish(self):
        for topic in (
            VACATION_COMMAND_TOPIC,
            SETTINGS_COMMAND_TOPIC,
            ACTION_COMMAND_PREFIX + "+",
            HA_STATUS_TOPIC,
        ):
            self.transport.subscribe(topic)
        self.publish_availability("online")
        self.publish_discovery()
        self.publish_state()
        if self.diagnostics is not None:
            self._last_diagnostics = self.diagnostics()
        self._connected = True

    def stop(self):
        if self._connected:
            self.publish_availability("offline")
        self._connected = False

    def set_restart_callback(self, callback):
        self.restart_callback = callback

    def status(self):
        return {
            "started": self._started,
            "connected": self._connected,
            "error": self.last_error,
        }

    def poll(self, now_ms=None):
        """Service pending inbound MQTT data without blocking other adapters."""
        if not self._started:
            return None
        now_ms = 0 if now_ms is None else now_ms
        if not self._connected:
            if self._connect_job is not None:
                if not self._connect_job["done"]:
                    return None
                job = self._connect_job
                self._connect_job = None
                if job["error"] is not None:
                    self.last_error = str(job["error"])
                    self._next_connect_ms = now_ms + 30000
                    print("MQTT connect error: " + self.last_error)
                else:
                    self._connected = True
                return None
            if now_ms < self._next_connect_ms:
                return None
            try:
                import _thread
                job = {"done": False, "error": None}
                self._connect_job = job
                _thread.start_new_thread(self._connect_worker, (job,))
            except Exception as error:
                self.last_error = str(error)
                self._next_connect_ms = now_ms + 30000
                print("MQTT connect error: " + self.last_error)
            return None
        if hasattr(self.transport, "poll"):
            try:
                self.last_error = None
                result = self.transport.poll(now_ms)
                if self.diagnostics is not None:
                    diagnostics = self.diagnostics()
                    if diagnostics != self._last_diagnostics:
                        self._last_diagnostics = diagnostics
                        self.publish_state()
                return result
            except Exception as error:
                self.last_error = str(error)
                print("MQTT poll error: " + self.last_error)
                self._connected = False
                self._next_connect_ms = now_ms + 30000
                return None
        return None

    def _connect_worker(self, job):
        try:
            self.transport.connect()
            self._subscribe_and_publish()
        except Exception as error:
            job["error"] = error
        job["done"] = True


    def publish_availability(self, status):
        self.transport.publish(AVAILABILITY_TOPIC, status, retain=True)

    def publish_state(self, snapshot=None):
        snapshot = dict(snapshot if snapshot is not None else self.controller.snapshot())
        if self.diagnostics is not None:
            snapshot["device"] = self.diagnostics()
        self.transport.publish(
            STATE_TOPIC,
            json.dumps(snapshot),
            retain=True,
        )

    def publish_result(self, result):
        self.transport.publish(RESULT_TOPIC, json.dumps(result), retain=False)

    def handle_message(self, topic, payload):
        """Process one decoded or wire-format MQTT message.

        Invalid messages are reported on the result topic and do not change
        controller state.  The returned value is useful to a platform callback
        and to desktop tests.
        """
        try:
            if isinstance(topic, bytes):
                topic = topic.decode("utf-8")
            if isinstance(payload, bytes):
                payload = payload.decode("utf-8")
            if topic == VACATION_COMMAND_TOPIC:
                command = json.loads(payload)
                command = {"type": "set_vacation", "vacation": command}
            elif topic == SETTINGS_COMMAND_TOPIC:
                command = json.loads(payload)
                command = {"type": "set_settings", "settings": command}
            elif topic.startswith(ACTION_COMMAND_PREFIX):
                action = topic[len(ACTION_COMMAND_PREFIX):]
                if action == "restart":
                    if self.restart_callback is None:
                        raise ValueError("restart is unavailable")
                    self.restart_callback()
                    return {"result": {"ok": True, "topic": topic}, "state": self.controller.snapshot()}
                command = {"type": "action", "action": action}
            elif topic == HA_STATUS_TOPIC:
                if payload == "online":
                    self.publish_discovery()
                    self.publish_state()
                return {"result": {"ok": True, "topic": topic}, "state": self.controller.snapshot()}
            else:
                raise ValueError("unsupported topic")
            snapshot = self.application.apply_command(command)
        except Exception as error:
            result = {"ok": False, "topic": topic, "error": str(error)}
            self.publish_result(result)
            return result

        result = {"ok": True, "topic": topic}
        self.publish_result(result)
        if not self._subscribed_to_changes:
            self.publish_state(snapshot)
        return {"result": result, "state": snapshot}

    def publish_discovery(self):
        """Publish a small, stable set of Home Assistant entities."""
        device = {
            "identifiers": [TOPIC_PREFIX],
            "name": "Vacation Countdown",
            "manufacturer": "Prototype",
            "model": "CrowPanel ESP32-S3",
        }
        entities = {
            "countdown": {
                "component": "sensor",
                "name": "Days until departure",
                "state_path": "days_until_departure",
                "icon": "mdi:calendar-clock",
                "unit": "d",
            },
            "state": {
                "component": "sensor",
                "name": "Vacation state",
                "state_path": "state",
                "icon": "mdi:airplane",
            },
            "destination": {
                "component": "sensor",
                "name": "Vacation destination",
                "state_path": "vacation.destination",
                "icon": "mdi:map-marker",
            },
            "departure_date": {"component": "sensor", "name": "Departure date", "state_path": "vacation.departure_date", "icon": "mdi:calendar"},
            "departure_time": {"component": "sensor", "name": "Departure time", "state_path": "vacation.departure_time", "icon": "mdi:clock-outline"},
            "wifi_rssi": {"component": "sensor", "name": "Wi-Fi signal", "state_path": "device.network.rssi", "icon": "mdi:wifi", "unit": "dBm"},
            "ip_address": {"component": "sensor", "name": "IP address", "state_path": "device.network.ip", "icon": "mdi:ip"},
            "time_valid": {"component": "binary_sensor", "name": "Time synchronized", "state_path": "device.time.valid", "icon": "mdi:clock-check"},
            "motion_state": {"component": "sensor", "name": "Motion state", "state_path": "device.motion.operation_state", "icon": "mdi:rotate-3d"},
            "fault": {
                "component": "sensor",
                "name": "Device fault",
                "value_template": "{{ value_json.fault or 'none' }}",
                "icon": "mdi:alert-circle",
            },
            "refresh": {
                "component": "button",
                "name": "Refresh display",
                "command_topic": ACTION_COMMAND_PREFIX + "refresh_display",
                "payload_press": "{}",
                "icon": "mdi:refresh",
            },
            "home": {
                "component": "button",
                "name": "Home all drums",
                "command_topic": ACTION_COMMAND_PREFIX + "home_all",
                "payload_press": "{}",
                "icon": "mdi:home-circle",
            },
            "restart": {
                "component": "button",
                "name": "Restart device",
                "command_topic": ACTION_COMMAND_PREFIX + "restart",
                "payload_press": "{}",
                "icon": "mdi:restart",
            },
        }
        for object_id, entity in entities.items():
            component = entity.pop("component")
            payload = {
                "unique_id": TOPIC_PREFIX + "_" + object_id,
                "name": entity.pop("name"),
                "state_topic": STATE_TOPIC,
                "availability_topic": AVAILABILITY_TOPIC,
                "device": device,
            }
            if "state_path" in entity:
                payload["value_template"] = "{{ value_json." + entity.pop("state_path") + " }}"
            if "value_template" in entity:
                payload["value_template"] = entity.pop("value_template")
            if "unit" in entity:
                payload["unit_of_measurement"] = entity.pop("unit")
            if "command_topic" in entity:
                payload["command_topic"] = entity.pop("command_topic")
                payload["payload_press"] = entity.pop("payload_press")
            payload.update(entity)
            topic = DISCOVERY_PREFIX + "/" + component + "/" + TOPIC_PREFIX + "/" + object_id + "/config"
            self.transport.publish(topic, json.dumps(payload), retain=True)
