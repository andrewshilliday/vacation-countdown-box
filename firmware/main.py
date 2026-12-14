"""CrowPanel MicroPython entry point."""

import network
import ntptime
import time
from machine import I2C, Pin, RTC

from firmware.application import ApplicationCoordinator
from firmware.app import ApplicationController
from firmware.artwork import ArtworkStore
from firmware.bitmap_font import FontFamily
from firmware.crowpanel_epaper import CrowPanelEpaper
from firmware.epaper import EinkRenderer
from firmware.mcp23017 import MCP23017
from firmware.mcp23017_motion import MCP23017Motion
from firmware.mqtt_service import MqttService
from firmware.mqtt_transport import UmqttTransport
from firmware.mqtt_config import MqttConfigStore
from firmware.ny_time import NewYorkClock
from firmware.http_service import DeviceHttpService
from firmware.runtime import FirmwareRuntime
from firmware.runtime_log import start_boot, write as log
from firmware.storage import ConfigurationStore, MaintenanceStore, TimeStore
from firmware.time_service import TimeService
from firmware.wifi_adapter import MicroPythonWifiAdapter
from firmware.wifi_service import WifiCredentialsStore, WifiService


CONFIG_PATH = "/config.json"
MAINTENANCE_PATH = "/maintenance.json"
WIFI_PATH = "/wifi.json"
MQTT_PATH = "/mqtt.json"
ARTWORK_PATH = "/artwork.pbm"
ARTWORK_DIR = "/artwork"
BITMAP_DIR = "/bitmap"
I2C_ADDRESS = 0x27
MOTION_ENABLED = True


def _initial_now(vacation):
    if vacation:
        return {"date": vacation["departure_date"], "time": vacation["departure_time"]}
    return {"date": "2000-01-01", "time": "00:00"}


def _create_runtime():
    store = ConfigurationStore(CONFIG_PATH)
    stored = store.load()
    controller = ApplicationController(_initial_now(stored["vacation"]), stored["vacation"], stored["settings"])
    application = ApplicationCoordinator(controller, store)

    wifi_adapter = MicroPythonWifiAdapter(network)
    wifi_adapter.set_hostname(stored["settings"]["hostname"])
    wifi_service = WifiService(wifi_adapter, WifiCredentialsStore(WIFI_PATH))
    time_store = TimeStore("/time.json")
    clock = NewYorkClock(wifi_service, time, ntptime, rtc=RTC())
    manual_epoch = time_store.load()
    if manual_epoch is not None:
        clock.set_epoch(manual_epoch)
    time_service = TimeService(clock.now, clock.is_valid, provider=clock)

    i2c = I2C(0, scl=Pin(15), sda=Pin(9), freq=400_000)
    expander = MCP23017(i2c, I2C_ADDRESS)
    maintenance_store = MaintenanceStore(MAINTENANCE_PATH)
    maintenance = maintenance_store.load()["calibration"]
    motion = MCP23017Motion(expander, maintenance, enabled=MOTION_ENABLED)
    mqtt = None
    mqtt_config = MqttConfigStore(MQTT_PATH).load()
    if mqtt_config is not None:
        try:
            transport = UmqttTransport(
                client_id=stored["settings"]["hostname"],
                server=mqtt_config["server"],
                port=mqtt_config["port"],
                user=mqtt_config["username"],
                password=mqtt_config["password"],
            )
            mqtt = MqttService(
                controller,
                transport,
                application=application,
                diagnostics=lambda: {
                    "network": wifi_service.status(),
                    "time": clock.status(),
                    "motion": {"operation_state": motion.operation_state, "available": motion.available},
                },
            )
            transport.set_message_handler(lambda topic, payload: mqtt.handle_message(topic, payload))
            mqtt.start()
        except Exception as error:
            print("MQTT unavailable: " + str(error))
            mqtt = None
    artwork_store = ArtworkStore(ARTWORK_PATH, ARTWORK_DIR)
    http = DeviceHttpService(
        application,
        wifi_service,
        maintenance_store,
        motion,
        artwork_store,
        time_provider=clock,
        time_store=time_store,
    )

    panel = CrowPanelEpaper()
    renderer = EinkRenderer(
        panel,
        {
            "branding": FontFamily(BITMAP_DIR, "barlow-bold", (23, 20, 17, 15, 14, 13, 12)),
            "destination": FontFamily(BITMAP_DIR, "barlow-bold", (72, 68, 64, 60, 56, 53, 48, 43, 40, 36, 32, 28, 24)),
            "subtitle": FontFamily(BITMAP_DIR, "barlow-bold", (26, 23, 20, 17, 15, 14, 13, 12)),
        },
        {
            "status": FontFamily(BITMAP_DIR, "plex-bold", (17, 14, 13, 12, 10)),
            "label": FontFamily(BITMAP_DIR, "plex-bold", (16, 15, 14, 13, 12, 10)),
            "value": FontFamily(BITMAP_DIR, "plex-bold", (26, 19, 18, 17, 16, 14, 13, 12, 11, 10)),
        },
        artwork_store,
        "/recovery",
    )
    http.set_display(renderer)
    http.mqtt = mqtt
    if mqtt is not None:
        mqtt.set_restart_callback(http.request_restart)
    return FirmwareRuntime(
        controller,
        time_service,
        network=wifi_service,
        http=http,
        mqtt=mqtt,
        display=renderer,
        motion=motion,
        application=application,
    )


def create_runtime():
    """Return the integrated board runtime."""
    return _create_runtime()


def main():
    start_boot()
    log("boot: creating runtime")
    try:
        runtime = create_runtime()
        log("boot: runtime ready")
        runtime.run_forever()
    except Exception as error:
        log("boot exception: " + str(error))
        raise


if __name__ == "__main__":
    main()
