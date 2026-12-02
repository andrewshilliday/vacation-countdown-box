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

    def start(self, request, now_ms):
        self.started.append((request, now_ms))

    def poll(self, now_ms):
        self.polls.append(now_ms)
        return self.done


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


def test_runtime_renders_when_time_changes_visible_countdown():
    current = [{"date": "2027-06-17", "time": "16:29"}]
    clock = lambda: current[0]
    display = FakeDisplay()
    motion = FakeMotion()
    value = runtime(clock, display=display, motion=motion)

    value.step(100)
    current[0] = {"date": "2027-06-17", "time": "16:30"}
    value.step(200)

    assert len(display.models) == 2
    assert display.models[-1]["countdown"] == 1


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


def test_adapter_failure_isolated_so_mqtt_still_gets_serviced():
    clock = lambda: {"date": "2027-06-17", "time": "16:29"}
    mqtt = FakeMqtt()
    value = runtime(clock, network=FailingNetwork(), mqtt=mqtt)

    status = value.step(100)

    assert mqtt.calls == [100]
    assert "network adapter failed" in status["fault"]


def test_native_framebuffer_budget_is_bounded():
    assert framebuffer_bytes() == 26928
