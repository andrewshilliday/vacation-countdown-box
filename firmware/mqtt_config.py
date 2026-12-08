"""Private MQTT broker configuration storage."""

try:
    import ujson as json
except ImportError:  # pragma: no cover
    import json


class MqttConfigError(ValueError):
    pass


def validate_mqtt_config(value):
    if not isinstance(value, dict):
        raise MqttConfigError("MQTT configuration must be an object")
    server = value.get("server")
    port = value.get("port", 1883)
    username = value.get("username", "")
    password = value.get("password", "")
    if not isinstance(server, str) or not server or len(server) > 253:
        raise MqttConfigError("MQTT server is required")
    if isinstance(port, bool) or not isinstance(port, int) or port < 1 or port > 65535:
        raise MqttConfigError("MQTT port must be between 1 and 65535")
    if not isinstance(username, str) or len(username) > 128:
        raise MqttConfigError("MQTT username is invalid")
    if not isinstance(password, str) or len(password) > 256:
        raise MqttConfigError("MQTT password is invalid")
    return {"server": server, "port": port, "username": username, "password": password}


class MqttConfigStore:
    def __init__(self, path):
        self.path = path

    def load(self):
        try:
            with open(self.path, "r") as handle:
                return validate_mqtt_config(json.loads(handle.read()))
        except OSError:
            return None
