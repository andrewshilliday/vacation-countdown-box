# Simulator

Reserved for desktop fake clock, motor/Hall and E Ink adapters and browser preview. Generate the current Classic Departures preview with:

```sh
.venv/bin/python tools/preview.py
```

Then open `simulator/preview.html` in a browser. This is a desktop SVG preview, not physical E Ink verification.

Run the local configuration dashboard with:

```sh
.venv/bin/python simulator/server.py
```

Then open `http://127.0.0.1:8000`. It exercises the same authoritative state and validation path that the future device HTTP and MQTT adapters will use. The root page is vacation configuration; `/settings` contains device settings, Wi-Fi setup, simulator time, status/actions and drum calibration.

Open `http://127.0.0.1:8000/clock` to see the complete simulated front face, including the E Ink panel and three mechanical countdown drums. Open `http://127.0.0.1:8000/settings` for device settings and calibration. The configuration page offers bundled travel artwork as well as image uploads; both are rendered through the same bounded black-and-white artwork format. It also includes simulated Wi-Fi setup. Both pages use the same local API shape as the future device UI.
