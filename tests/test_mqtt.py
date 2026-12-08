import json

from firmware.app import ApplicationController
from firmware.application import ApplicationCoordinator
from firmware.mqtt_contract import (
    ACTION_COMMAND_PREFIX,
    AVAILABILITY_TOPIC,
    SETTINGS_COMMAND_TOPIC,
    STATE_TOPIC,
    VACATION_COMMAND_TOPIC,
    HA_STATUS_TOPIC,
)
from firmware.mqtt_service import MqttService
from firmware.storage import ConfigurationStore


class FakeTransport:
    def __init__(self):
        self.subscriptions = []
        self.published = []

    def subscribe(self, topic):
        self.subscriptions.append(topic)

    def publish(self, topic, payload, retain=False):
        self.published.append((topic, payload, retain))


def vacation():
    return {
        "destination": "Rome",
        "departure_date": "2027-06-18",
        "departure_time": "16:30",
        "duration_days": 7,
    }


def now():
    return {"date": "2027-06-17", "time": "16:29"}


def payloads(transport, topic):
    return [json.loads(payload) for item_topic, payload, _ in transport.published if item_topic == topic]


def test_start_publishes_availability_state_and_home_assistant_discovery():
    transport = FakeTransport()
    service = MqttService(ApplicationController(now()), transport)

    service.start()

    assert transport.subscriptions == [
        VACATION_COMMAND_TOPIC,
        SETTINGS_COMMAND_TOPIC,
        ACTION_COMMAND_PREFIX + "+",
        HA_STATUS_TOPIC,
    ]
    assert (AVAILABILITY_TOPIC, "online", True) in transport.published
    assert any(topic.startswith("homeassistant/") for topic, _, _ in transport.published)
    assert payloads(transport, STATE_TOPIC)[-1]["state"] == "unplanned"
    assert "display" not in payloads(transport, STATE_TOPIC)[-1]


def test_fault_discovery_maps_clear_fault_to_explicit_none_state():
    transport = FakeTransport()
    service = MqttService(ApplicationController(now()), transport)

    service.start()

    topic, payload, retained = next(
        item for item in transport.published
        if item[0] == "homeassistant/sensor/vacation-countdown/fault/config"
    )
    assert retained is True
    assert json.loads(payload)["value_template"] == "{{ value_json.fault or 'none' }}"


def test_vacation_command_updates_controller_and_publishes_state():
    transport = FakeTransport()
    service = MqttService(ApplicationController(now()), transport)

    result = service.handle_message(VACATION_COMMAND_TOPIC, json.dumps(vacation()).encode())

    assert result["result"]["ok"]
    assert result["state"]["state"] == "scheduled"
    assert result["state"]["target"] == ["0", "0", "2"]
    assert payloads(transport, STATE_TOPIC)[-1]["vacation"]["destination"] == "Rome"


def test_invalid_command_is_reported_without_changing_state():
    transport = FakeTransport()
    service = MqttService(ApplicationController(now()), transport)

    result = service.handle_message(VACATION_COMMAND_TOPIC, json.dumps({"destination": ""}))

    assert result["ok"] is False
    assert service.controller.snapshot()["state"] == "unplanned"


def test_action_topic_uses_same_controller_command_path():
    transport = FakeTransport()
    service = MqttService(ApplicationController(now()), transport)

    result = service.handle_message(ACTION_COMMAND_PREFIX + "refresh_display", "{}")

    assert result["result"]["ok"]
    assert service.controller.snapshot()["motion_pending"]


def test_action_topic_accepts_empty_button_payload():
    transport = FakeTransport()
    service = MqttService(ApplicationController(now()), transport)

    result = service.handle_message(ACTION_COMMAND_PREFIX + "refresh_display", b"")

    assert result["result"]["ok"]


def test_action_topic_accepts_bytes_topic_from_umqtt():
    transport = FakeTransport()
    service = MqttService(ApplicationController(now()), transport)

    result = service.handle_message((ACTION_COMMAND_PREFIX + "home_all").encode(), b"{}")

    assert result["result"]["ok"]


def test_home_assistant_birth_republishes_discovery():
    transport = FakeTransport()
    service = MqttService(ApplicationController(now()), transport)

    result = service.handle_message(HA_STATUS_TOPIC.encode(), b"online")

    assert result["result"]["ok"]
    assert any(topic.startswith("homeassistant/") for topic, _, _ in transport.published)


def test_coordinator_persists_mqtt_configuration_and_publishes_clock_changes(tmp_path):
    transport = FakeTransport()
    controller = ApplicationController(now())
    store = ConfigurationStore(str(tmp_path / "config.json"))
    application = ApplicationCoordinator(controller, store)
    service = MqttService(controller, transport, application)
    service.start()

    application.set_vacation(vacation())
    assert store.load()["vacation"]["destination"] == "Rome"
    before = len(payloads(transport, STATE_TOPIC))

    application.set_now({"date": "2027-06-18", "time": "16:30"})
    states = payloads(transport, STATE_TOPIC)
    assert len(states) == before + 1
    assert states[-1]["state"] == "active"
