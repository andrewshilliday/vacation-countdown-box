"""Thin MicroPython WLAN adapter.

This uses the standard MicroPython ``network`` API, but is intentionally not
constructed by ``main.py`` until the exact CrowPanel firmware/build is known.
"""


class MicroPythonWifiAdapter:
    def __init__(self, network_module, station_interface=None, ap_interface=None):
        self.network = network_module
        station_interface = station_interface or network_module.STA_IF
        ap_interface = ap_interface or network_module.AP_IF
        self.station = network_module.WLAN(station_interface)
        self.ap = network_module.WLAN(ap_interface)

    def start_connect(self, ssid, password):
        self.ap.active(False)
        self.station.active(True)
        if not self.station.isconnected():
            self.station.connect(ssid, password)

    def isconnected(self):
        return self.station.active() and self.station.isconnected()

    def start_ap(self, ssid="vacation-countdown-setup"):
        self.station.active(False)
        self.ap.active(True)
        self.ap.config(essid=ssid, authmode=self.network.AUTH_OPEN)

    def poll(self, now_ms):
        return None
