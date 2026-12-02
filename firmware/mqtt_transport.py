"""Small adapter around micropython-lib's ``umqtt.simple`` client."""


class UmqttTransport:
    """Expose the transport methods expected by :class:`MqttService`.

    The import is delayed so the portable application and desktop tests do not
    require an MQTT package. The runtime should call ``poll`` frequently;
    ``check_msg`` is the non-blocking umqtt method.
    """

    def __init__(self, client=None, client_id=None, server=None, **options):
        if client is None:
            from umqtt.simple import MQTTClient
            if client_id is None or server is None:
                raise ValueError("client_id and server are required")
            client = MQTTClient(client_id, server, **options)
        self.client = client

    def connect(self):
        return self.client.connect()

    def disconnect(self):
        return self.client.disconnect()

    def subscribe(self, topic):
        return self.client.subscribe(_as_bytes(topic))

    def publish(self, topic, payload, retain=False):
        return self.client.publish(_as_bytes(topic), _as_bytes(payload), retain=retain)

    def set_message_handler(self, handler):
        self.client.set_callback(handler)

    def poll(self, now_ms=None):
        return self.client.check_msg()


def _as_bytes(value):
    if isinstance(value, bytes):
        return value
    return str(value).encode("utf-8")
