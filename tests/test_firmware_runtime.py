from firmware.app import ApplicationController
from firmware.runtime import FirmwareRuntime
from firmware.time_service import TimeService
from firmware.resource_budget import framebuffer_bytes


def vacation():
    return {
        "destination": "Rome",
        "departure_date": "2027-06-18",
        "departure_time": "16:30",
        "duration_days": 7,
    }


class FakeNetwork:
    def __init__(self):
        self.calls = []

    def poll(self, now_ms):
        self.calls.append(now_ms)


class RecoveryNetwork(FakeNetwork):
    def status(self):
        return {
            "recovery_ap": True,
            "recovery_ssid": "vacation-countdown-setup",
            "recovery_url": "http://192.168.4.1/settings",
        }


class ConnectedNetwork(RecoveryNetwork):
    def status(self):
        return {"state": "connected", "recovery_ap": False, "ip": "192.168.1.20"}


class TimeSyncService(TimeService):
    def status(self):
        return {"valid": False, "last_error": "DNS failure"}


class FakeMqtt(FakeNetwork):
    pass


class FailingNetwork:
    def poll(self, now_ms):
        raise RuntimeError("network adapter failed")


class FakeDisplay:
    def __init__(self):
        self.models = []

    def render(self, model):
        self.models.append(model)


class FakeMotion:
    available = True

    def __init__(self):
        self.started = []
        self.polls = []
        self.done = False
        self.fail_start = False
        self.fail_poll = False

    def start(self, request, now_ms):
        if self.fail_start:
            raise RuntimeError("motion start failed")
        self.started.append((request, now_ms))

    def poll(self, now_ms):
        if self.fail_poll:
            raise RuntimeError("motion poll failed")
        self.polls.append(now_ms)
        return self.done


class HomingMotion(FakeMotion):
    operation_state = "homing"


def runtime(clock, **adapters):
    controller = ApplicationController(clock(), vacation())
    return FirmwareRuntime(controller, TimeService(clock), **adapters)


def test_runtime_services_network_during_nonblocking_motion_and_renders_once():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    network = FakeNetwork()
    mqtt = FakeMqtt()
    display = FakeDisplay()
    motion = FakeMotion()
    value = runtime(clock, network=network, mqtt=mqtt, display=display, motion=motion)

    first = value.step(100)
    second = value.step(200)

    assert first["ready"]
    assert network.calls == [100, 200]
    assert mqtt.calls == [100, 200]
    assert len(motion.started) == 1
    assert motion.polls == [200]
    assert len(display.models) == 1
    assert second["motion_active"]


def test_runtime_keeps_motion_cadence_separate_from_slow_services():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    network = FakeNetwork()
    mqtt = FakeMqtt()
    motion = FakeMotion()
    value = runtime(clock, network=network, mqtt=mqtt, motion=motion)

    value.step(100)
    value.step(105)
    value.step(110)
    value.step(205)

    assert network.calls == [100, 205]
    assert mqtt.calls == [100, 205]
    assert motion.polls == [105, 110, 205]


def test_runtime_does_not_refresh_when_only_mechanical_countdown_changes():
    current = [{"date": "2027-06-17", "time": "16:29"}]
    clock = lambda: current[0]
    display = FakeDisplay()
    motion = FakeMotion()
    trip = dict(vacation(), departure_date="2027-07-20")
    value = FirmwareRuntime(ApplicationController(clock(), trip), TimeService(clock), display=display, motion=motion)

    value.step(100)
    current[0] = {"date": "2027-06-18", "time": "16:29"}
    value.step(200)

    assert len(display.models) == 1


def test_runtime_does_not_claim_motion_complete_without_motion_adapter():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    value = runtime(clock)

    value.step(100)

    assert value.controller.snapshot()["motion_pending"]
    assert value.status()["motion_active"] is False


def test_runtime_enters_recovery_when_time_is_unavailable():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    service = TimeService(clock, is_valid=lambda: False)
    value = FirmwareRuntime(ApplicationController(clock(), vacation()), service)

    status = value.step(100)

    assert status["ready"] is False
    assert status["time"] is None
    assert "unavailable" in status["fault"]


def test_runtime_clears_transient_time_fault_after_recovery():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    valid = [False]
    service = TimeService(clock, is_valid=lambda: valid[0])
    value = FirmwareRuntime(ApplicationController(clock(), vacation()), service)

    value.step(100)
    valid[0] = True
    status = value.step(200)

    assert status["fault"] is None
    assert value.controller.snapshot()["fault"] is None


def test_runtime_renders_immediately_after_vacation_change():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    display = FakeDisplay()
    value = FirmwareRuntime(ApplicationController(clock(), None), TimeService(clock), display=display)

    value.step(100)
    value.controller.set_vacation(vacation())
    value.step(200)

    assert len(display.models) == 2
    assert display.models[-1]["content"]["destination"] == "Rome"


def test_runtime_only_shows_ip_during_initial_boot_window():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    display = FakeDisplay()
    motion = HomingMotion()
    value = FirmwareRuntime(
        ApplicationController(clock(), vacation()),
        TimeService(clock),
        network=ConnectedNetwork(),
        display=display,
        motion=motion,
    )

    value.step(100)
    assert display.models[-1]["content"]["device_ip"] == "192.168.1.20"

    motion.done = True
    value.step(value.BOOT_IP_DISPLAY_MS + 100)
    assert display.models[-1]["content"]["device_ip"] == "192.168.1.20"

    value.step(value.BOOT_IP_DISPLAY_MS + 200)
    assert "device_ip" not in display.models[-1]["content"]


def test_unplanned_prompt_toggles_between_artwork_and_qr():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    display = FakeDisplay()
    value = FirmwareRuntime(ApplicationController(clock(), None), TimeService(clock), display=display)

    value.step(100)
    assert display.models[-1]["content"]["trip_prompt_mode"] == "artwork"

    value.step(value.TRIP_PROMPT_TOGGLE_MS + 100)
    assert display.models[-1]["content"]["trip_prompt_mode"] == "qr"


def test_unplanned_prompt_toggle_waits_until_motion_is_idle():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    display = FakeDisplay()
    motion = FakeMotion()
    value = FirmwareRuntime(ApplicationController(clock(), None), TimeService(clock), display=display, motion=motion)

    value.step(100)
    assert display.models[-1]["content"]["trip_prompt_mode"] == "artwork"
    value.step(value.TRIP_PROMPT_TOGGLE_MS + 100)
    assert len(display.models) == 1

    motion.done = True
    value.step(value.TRIP_PROMPT_TOGGLE_MS + 200)
    value.step(value.TRIP_PROMPT_TOGGLE_MS + 300)
    assert display.models[-1]["content"]["trip_prompt_mode"] == "qr"


def test_runtime_renders_wifi_setup_instructions_when_recovery_ap_is_active():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    service = TimeService(clock, is_valid=lambda: False)
    display = FakeDisplay()
    network = RecoveryNetwork()
    value = FirmwareRuntime(ApplicationController(clock(), vacation()), service, network=network, display=display)

    value.step(100)
    value.step(200)

    assert len(display.models) == 1
    recovery = display.models[0]
    assert recovery["state"] == "wifi_setup"
    assert recovery["content"]["recovery"]["ssid"] == "vacation-countdown-setup"
    assert recovery["content"]["recovery"]["url"] == "http://192.168.4.1/settings"


def test_runtime_shows_time_sync_recovery_when_wifi_is_connected():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    display = FakeDisplay()
    value = FirmwareRuntime(
        ApplicationController(clock(), vacation()),
        TimeSyncService(clock, is_valid=lambda: False),
        network=ConnectedNetwork(),
        display=display,
    )

    value.step(100)

    model = display.models[0]
    assert model["content"]["status"] == "TIME SYNC ERROR"
    assert model["content"]["recovery"]["message"] == "WAITING FOR NETWORK TIME"


def test_runtime_does_not_start_pending_automatic_motion_without_valid_time():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    motion = FakeMotion()
    service = TimeService(clock, is_valid=lambda: False)
    value = FirmwareRuntime(ApplicationController(clock(), vacation()), service, motion=motion)

    status = value.step(100)

    assert not motion.started
    assert status["motion_active"] is False
    assert value.controller.snapshot()["motion_pending"]


def test_runtime_finishes_active_motion_during_time_recovery():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    valid = [True]
    service = TimeService(clock, is_valid=lambda: valid[0])
    motion = FakeMotion()
    value = FirmwareRuntime(ApplicationController(clock(), vacation()), service, motion=motion)

    value.step(100)
    motion.done = True
    valid[0] = False
    status = value.step(200)

    assert len(motion.started) == 1
    assert motion.polls == [200]
    assert status["motion_active"] is False


def test_runtime_requeues_motion_when_start_fails():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    motion = FakeMotion()
    motion.fail_start = True
    value = runtime(clock, motion=motion)

    status = value.step(100)

    assert status["motion_active"] is False
    assert value.controller.snapshot()["motion_pending"]
    assert "motion start failed" in status["fault"]


def test_runtime_requeues_motion_when_active_poll_fails():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    motion = FakeMotion()
    value = runtime(clock, motion=motion)
    value.step(100)
    motion.fail_poll = True

    status = value.step(200)

    assert status["motion_active"] is False
    assert value.controller.snapshot()["motion_pending"]
    assert "motion poll failed" in status["fault"]


def test_adapter_failure_isolated_so_mqtt_still_gets_serviced():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    mqtt = FakeMqtt()
    value = runtime(clock, network=FailingNetwork(), mqtt=mqtt)

    status = value.step(100)

    assert mqtt.calls == [100]
    assert "network adapter failed" in status["fault"]


def test_native_framebuffer_budget_is_bounded():
    assert framebuffer_bytes() == 26928
