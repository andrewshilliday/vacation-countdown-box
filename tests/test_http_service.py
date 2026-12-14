import json

from firmware.http_service import DeviceHttpService


class FakeApplication:
    def __init__(self):
        self.actions = []

    def snapshot(self):
        return {"settings": {"animation": {"style": "staggered", "stagger_ms": 200}}, "state": "unplanned"}

    def request_action(self, action):
        self.actions.append(action)
        return self.snapshot()


class FakeWifi:
    def status(self):
        return {"state": "connected"}


class FakeMotion:
    available = True
    maintenance_active = False
    operation_state = "idle"

    def maintenance_status(self, index):
        return {"current_position": None, "homed": False, "active": False, "active_drum": None}


class FakeStore:
    def load(self):
        return {
            "drum_%d" % index: {
                "steps_per_revolution": 2048,
                "step_interval_ms": 5,
                "character_order": ["0", "9", "8", "7", "6", "5", "4", "3", "2", "1", "blank", "pictograph"],
                "character_positions": {character: None for character in ("0", "9", "8", "7", "6", "5", "4", "3", "2", "1", "blank", "pictograph")},
            }
            for index in range(3)
        }


def service():
    value = DeviceHttpService.__new__(DeviceHttpService)
    value.application = FakeApplication()
    value.wifi_service = FakeWifi()
    value.maintenance_store = FakeStore()
    value.maintenance = value.maintenance_store.load()
    value.motion = FakeMotion()
    value.artwork_store = None
    value.time_provider = None
    value.time_store = None
    value.display = None
    value.restart_requested = False
    value.mqtt = None
    value.last_action = None
    return value


def test_state_api_includes_motion_operation_state():
    status, _, body = service()._handle("GET", "/api/state", {})

    assert status == 200
    state = json.loads(body)
    assert state["motion"]["operation_state"] == "idle"
    assert "runtime" in state
    assert "memory" in state["runtime"]


def test_display_action_requests_refresh():
    value = service()

    status, _, body = value._handle("POST", "/api/maintenance/actions/test_display", {})

    assert status == 200
    assert value.application.actions == ["refresh_display"]


def test_restart_endpoint_queues_reboot_response():
    value = service()

    status, _, body = value._handle("POST", "/api/restart", {})

    assert status == 202
    assert json.loads(body)["restarting"] is True
    assert value.restart_requested is True
