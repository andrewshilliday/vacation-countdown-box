from io import BytesIO
from pathlib import Path

from PIL import Image

from firmware.artwork import ARTWORK_HEIGHT, ARTWORK_WIDTH, BUILTIN_ARTWORKS, ArtworkStore, pbm_pixels, pbm_to_svg, validate_pbm
from firmware.epaper import EinkRenderer, FrameBuffer
from firmware.mqtt_transport import UmqttTransport
from firmware.wifi_service import WifiService, validate_credentials
from firmware.wifi_adapter import MicroPythonWifiAdapter
from simulator.epaper_preview import render_png
from firmware.display import compose_display, compose_recovery_display


def pbm():
    row_bytes = (ARTWORK_WIDTH + 7) // 8
    payload = bytearray(row_bytes * ARTWORK_HEIGHT)
    payload[0] = 0b10000000
    return b"P4\n203 128\n" + bytes(payload)


def test_uploaded_artwork_is_bounded_and_decodes_to_black_white(tmp_path):
    data = pbm()
    assert validate_pbm(data)["kind"] == "uploaded"
    assert pbm_pixels(data)[0][0]
    assert "<svg" in pbm_to_svg(data).decode("utf-8")

    store = ArtworkStore(str(tmp_path / "artwork.pbm"))
    store.save(data)
    assert store.descriptor()["width"] == 203
    assert store.load() == data


def test_bundled_artwork_is_available_through_the_same_store():
    root = Path(__file__).parents[1]
    store = ArtworkStore(
        str(root / "simulator" / "unused-artwork.pbm"),
        str(root / "assets" / "artwork"),
    )

    assert {item["id"] for item in BUILTIN_ARTWORKS} == {
        "tropical", "camping", "roadtrip", "malmo", "nyc", "skiing", "hiking",
        "cruise", "bicycling", "amusement", "yosemite", "yellowstone", "grand-canyon",
        "acadia", "zion", "paris", "rome", "london", "tokyo"
    }
    labels = {item["id"]: item["label"] for item in BUILTIN_ARTWORKS}
    assert labels["camping"] == "Camping"
    assert labels["malmo"] == "Malmö, Sweden"
    data = store.load_for({"kind": "builtin", "id": "rome"})
    assert validate_pbm(data)["width"] == 203
    assert validate_pbm(store.load_for({"kind": "builtin", "id": "roadtrip"}))["height"] == 128
    assert validate_pbm(store.load_for({"kind": "builtin", "id": "grand-canyon"}))["width"] == 203
    assert validate_pbm(store.load_for({"kind": "builtin", "id": "zion"}))["height"] == 128


class FakeFont:
    def draw(self, framebuffer, text, x, baseline, black):
        framebuffer.pixel(x, baseline - 1, black)


class FakePanel:
    def __init__(self):
        self.frames = []

    def update(self, data):
        self.frames.append(data)


def test_framebuffer_and_eink_renderer_refresh_only_when_model_changes():
    framebuffer = FrameBuffer(8, 1)
    framebuffer.clear()
    framebuffer.pixel(0, 0)
    assert framebuffer.data == bytearray([128])
    panel = FakePanel()
    renderer = EinkRenderer(panel, FakeFont(), FakeFont())
    model = {
        "width": 792,
        "height": 272,
        "content": {"branding": "NEXT", "status": "READY", "destination_label": "DESTINATION", "destination": "ROME", "subtitle": None, "artwork": None, "date": "18 JUN 2027", "time": "16:30", "transportation": {"mode": "none"}},
    }
    assert renderer.render(model)
    assert not renderer.render(dict(model, countdown=1))
    assert len(panel.frames) == 1
    renderer.force_refresh()
    assert renderer.render(model)
    assert len(panel.frames) == 2


def test_simulator_png_uses_authoritative_eink_renderer():
    model = compose_display(
        "scheduled",
        {
            "destination": "ROME",
            "subtitle": "ITALY",
            "departure_date": "2027-06-18",
            "departure_time": "16:30",
            "artwork": {"kind": "builtin", "id": "rome"},
            "transportation": {"mode": "none"},
        },
        countdown=199,
    )

    root = Path(__file__).parents[1]
    store = ArtworkStore(
        str(root / "simulator" / "unused-artwork.pbm"),
        str(root / "assets" / "artwork"),
    )
    png = render_png(model, store)

    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert Image.open(BytesIO(png)).size == (792, 272)


def test_recovery_display_contains_setup_instructions_and_qr_references():
    model = compose_recovery_display(True)
    recovery = model["content"]["recovery"]
    assert model["state"] == "wifi_setup"
    assert recovery["ssid"] == "vacation-countdown-setup"
    assert recovery["url"] == "http://192.168.4.1/settings"
    assert recovery["wifi_qr"] == "wifi.pbm"
    assert recovery["url_qr"] == "url.pbm"


def test_recovery_display_renders_static_qr_assets_through_shared_renderer():
    png = render_png(compose_recovery_display(True))
    assert Image.open(BytesIO(png)).size == (792, 272)


def test_recovery_qr_assets_are_scaled_for_panel_scanning():
    root = Path(__file__).parents[1]
    assert (root / "assets" / "recovery" / "wifi.pbm").read_bytes().splitlines()[1] == b"148 148"
    assert (root / "assets" / "recovery" / "url.pbm").read_bytes().splitlines()[1] == b"148 148"
    assert (root / "assets" / "recovery" / "plan.pbm").read_bytes().splitlines()[1] == b"111 111"


class FakeWifiAdapter:
    def __init__(self):
        self.connected = False
        self.started = []

    def start_connect(self, ssid, password):
        self.started.append((ssid, password))
        self.connected = True

    def isconnected(self):
        return self.connected


class StoredWifiAdapter:
    def __init__(self):
        self.connected = False
        self.started = []
        self.ap_started = False

    def start_connect(self, ssid, password):
        self.started.append((ssid, password))

    def start_ap(self):
        self.ap_started = True

    def isconnected(self):
        return self.connected


def test_wifi_service_persists_redacted_status_and_connects_cooperatively(tmp_path):
    assert validate_credentials({"ssid": "Vacation", "password": "secret"})["ssid"] == "Vacation"
    adapter = FakeWifiAdapter()
    from firmware.wifi_service import WifiCredentialsStore

    service = WifiService(adapter, WifiCredentialsStore(str(tmp_path / "wifi.json")))
    status = service.configure({"ssid": "Vacation", "password": "secret"})
    service.poll(0)
    service.poll(1)

    assert status["ssid"] == "Vacation"
    assert "password" not in service.status()
    assert adapter.started == [("Vacation", "secret")]
    assert service.status()["state"] == "connected"


def test_wifi_service_reconnects_using_stored_credentials_after_restart(tmp_path):
    from firmware.wifi_service import WifiCredentialsStore

    store = WifiCredentialsStore(str(tmp_path / "wifi.json"))
    store.save({"ssid": "Vacation", "password": "secret"})
    adapter = StoredWifiAdapter()
    service = WifiService(adapter, store, retry_ms=10)

    assert service.status()["state"] == "connecting"
    service.poll(0)

    assert adapter.started == [("Vacation", "secret")]


def test_wifi_service_enters_recovery_after_repeated_failed_connections(tmp_path):
    from firmware.wifi_service import WifiCredentialsStore

    store = WifiCredentialsStore(str(tmp_path / "wifi.json"))
    store.save({"ssid": "Vacation", "password": "secret"})
    adapter = StoredWifiAdapter()
    service = WifiService(adapter, store, retry_ms=10, failure_threshold=2)

    service.poll(0)
    service.poll(10)
    assert not adapter.ap_started
    service.poll(20)
    service.poll(30)

    assert adapter.started == [("Vacation", "secret"), ("Vacation", "secret")]
    assert adapter.ap_started
    assert service.status()["state"] == "recovery"
    assert service.status()["recovery_ap"]


def test_wifi_service_starts_recovery_ap_without_credentials():
    class RecoveryAdapter:
        def __init__(self):
            self.started = False

        def start_ap(self):
            self.started = True

        def isconnected(self):
            return False

    adapter = RecoveryAdapter()
    service = WifiService(adapter)
    status = service.poll(0)
    assert adapter.started
    assert status["recovery_ap"]


def test_micropython_wifi_adapter_uses_station_and_ap_interfaces():
    class FakeWlan:
        def __init__(self, interface):
            self.interface = interface
            self.active_state = False
            self.connected = False
            self.configured = None
            self.ip_configuration = None

        def active(self, value=None):
            if value is not None:
                self.active_state = value
            return self.active_state

        def isconnected(self):
            return self.connected

        def connect(self, ssid, password):
            self.configured = (ssid, password)
            self.connected = True

        def config(self, **kwargs):
            self.configured = kwargs

        def ifconfig(self, value=None):
            if value is not None:
                self.ip_configuration = value
            return self.ip_configuration

    class Network:
        STA_IF = 0
        AP_IF = 1
        AUTH_OPEN = 0

        def __init__(self):
            self.instances = []

        def WLAN(self, interface):
            value = FakeWlan(interface)
            self.instances.append(value)
            return value

    network = Network()
    adapter = MicroPythonWifiAdapter(network)
    adapter.start_connect("Vacation", "secret")
    assert adapter.isconnected()
    adapter.start_ap()
    assert network.instances[1].configured["essid"] == "vacation-countdown-setup"
    assert network.instances[1].ip_configuration[0] == "192.168.4.1"


def test_umqtt_transport_adapts_wire_types_and_non_blocking_poll():
    class FakeMqttClient:
        def __init__(self):
            self.calls = []

        def connect(self):
            self.calls.append(("connect",))

        def disconnect(self):
            self.calls.append(("disconnect",))

        def subscribe(self, topic):
            self.calls.append(("subscribe", topic))

        def publish(self, topic, payload, retain=False):
            self.calls.append(("publish", topic, payload, retain))

        def set_callback(self, handler):
            self.calls.append(("callback", handler))

        def check_msg(self):
            self.calls.append(("check_msg",))
            return "message"

    client = FakeMqttClient()
    transport = UmqttTransport(client=client)
    handler = object()
    transport.set_message_handler(handler)
    transport.subscribe("vacation-countdown/state")
    transport.publish("vacation-countdown/result", {"ok": True}, retain=True)

    assert transport.poll(123) == "message"
    assert client.calls == [
        ("callback", handler),
        ("subscribe", b"vacation-countdown/state"),
        ("publish", b"vacation-countdown/result", b"{'ok': True}", True),
        ("check_msg",),
    ]
