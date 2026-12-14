# Software architecture

This document describes the implemented prototype. The [requirements](requirements.md)
define user-visible behavior; [hardware.md](hardware.md) defines the documented
wiring and electrical interfaces; and
[commissioning-status.md](commissioning-status.md) records observed device
evidence and unresolved physical checks.

## System structure

```mermaid
flowchart TD
  Web[HTTP settings UI] --> Coord[Application coordinator]
  HA[Home Assistant / MQTT] --> Coord
  Coord --> Controller[Application controller]
  Controller --> Rules[Countdown and lifecycle rules]
  Controller --> Store[Versioned configuration storage]
  Controller --> Runtime[Cooperative runtime]
  Runtime --> Wifi[Wi-Fi and New York time]
  Runtime --> Motion[Split-flap motion]
  Runtime --> Display[Shared E Ink renderer]
  Motion --> IO[MCP23017, ULN2003, steppers and Hall sensors]
  Display --> Panel[CrowPanel E Ink driver]
```

The application controller is the single authority for vacation, settings,
countdown state, display content and desired mechanical characters. HTTP and
MQTT commands use the application coordinator, which validates, persists and
notifies listeners through one transaction path.

The runtime is cooperative. Network, HTTP and MQTT work is throttled and
bounded; motion is polled at the fast cadence; E Ink rendering is performed
only when visible content changes or a refresh is requested. No thread writes
the expander concurrently with another owner.

## Firmware modules

| Module | Responsibility |
|---|---|
| `main.py` | CrowPanel entry point and adapter composition |
| `runtime.py` | Cooperative service loop and readiness/recovery behavior |
| `app.py`, `application.py` | Authoritative state, transactions and notifications |
| `countdown.py`, `date_math.py`, `time_service.py`, `ny_time.py` | Pure lifecycle rules and New York local time |
| `config.py`, `storage.py` | Validated schemas and atomic local persistence |
| `mcp23017.py`, `mcp23017_motion.py`, `motion.py` | Expander I/O, homing, calibration and forward motion |
| `display.py`, `epaper.py`, `bitmap_font.py` | Shared display model, bitmap renderer and font loading |
| `crowpanel_epaper.py` | 792 × 272 dual-controller panel adapter |
| `wifi_adapter.py`, `wifi_service.py` | Station reconnect and setup AP |
| `http_service.py` | Device settings, artwork and calibration API |
| `mqtt_service.py`, `mqtt_transport.py`, `mqtt_contract.py` | Optional Home Assistant/MQTT integration |
| `artwork.py` | Built-in and bounded uploaded PBM artwork |
| `resource_budget.py` | Optional memory diagnostics |

The desktop simulator imports the same portable display model and E Ink
renderer. It uses Pillow only in the desktop PNG adapter; Pillow is not a
firmware dependency.

## Application state and lifecycle

The persisted configuration contains one vacation, device settings and
calibration. Wi-Fi credentials are stored separately and are never included in
public state or MQTT payloads. Artwork is stored as a bounded PBM file rather
than embedded in routine JSON state.

The lifecycle is:

1. Load and validate persisted configuration.
2. Initialize hardware with motor coils released.
3. Connect to Wi-Fi and establish valid New York local time.
4. If time is unavailable, do not calculate or animate a countdown. When the
   setup AP is active, show its SSID, settings URL and QR codes on E Ink.
5. With valid time, evaluate unplanned, scheduled, active or completed state.
6. Home and reconcile automatic targets when required by the persisted motion
   setting; do not replay missed daily movements. Startup and explicit
   collective homing always establish the physical reference first.

Completed trips return to the unplanned presentation. Active trips display the
calibrated pictograph on all three drums. Countdown values are three digits and
are limited to 999 days.

## Mechanical model

Each drum has twelve configurable character positions: `0`–`9`, `blank` and
`pictograph`. The installed order is not assumed. Calibration records each
character's absolute step position relative to the Hall home reference;
automatic target lookup uses that table.

Homing and calibration are separate operations. Homing finds the Hall
activation edge in the forward direction. Calibration identifies the visible
character at a selected position and permits independent fine tuning. The
first recorded character seeds nominal 1/12-revolution positions; the user can
replace every position manually.

Settings also provides a non-persistent simultaneous position test. It accepts
any selected combination of drums, moves selected drums through their recorded
character positions together, and pauses between positions so physical
alignment can be inspected. It requires the selected drums to be homed and
fully recorded.

The device settings include a persisted automatic pre-update homing choice.
It defaults to enabled. When disabled, automatic target changes move directly
only while all drums have a known homed position; startup and explicit
collective homing are not skipped.

Each drum also persists its own steps-per-revolution, homing limit, step
interval and direction. Settings can apply the same motor values to all drums
as a convenience, while calibration remains per-drum. Startup homing can be
disabled; the first later automatic move still homes if the physical position
has not yet been established.

The current hardware configuration uses 1:1 gearing, full-step drive and a
2048-step starting value per Hall cycle. Each drum's measured value and
character positions are persisted through Settings. Motion is bounded,
staggered by default, releases coils at rest and treats failed movement as an
unknown physical position until collective recovery homing completes.

## E Ink model

The renderer uses a 792 × 272 landscape, pure black-and-white framebuffer.
Barlow Condensed is used for primary display text; IBM Plex Mono is used for
structured travel data and labels. Text is measured against available bitmap
font sizes and reduced to fit, with an ellipsis only when necessary.

The Classic Departures layout contains the header, destination/subtitle,
optional 203 × 128 artwork, divider, date, time and transportation region.
The simulator's `/api/epaper.png` output is produced by the same renderer that
feeds the device panel. The recovery screen is another display model, not a
separate browser-only implementation.

The recovery AP is open and uses SSID `vacation-countdown-setup` at
`192.168.4.1`. Its settings URL is `http://192.168.4.1/settings`.

## HTTP and MQTT boundary

The device serves `/`, `/clock`, `/settings`, state/configuration APIs,
artwork upload/catalog APIs, calibration APIs, `/api/diagnostics/log` and a
signed local-network `/api/update` application package endpoint. Updates use
HMAC authentication, safe relative paths, atomic writes and require a reboot.

MQTT is optional. It publishes authoritative state and availability, accepts
validated vacation/settings/action commands, and cannot prevent normal local
operation when unavailable. Credentials are never returned in status.

## Prototype scope

The prototype intentionally supports `America/New_York`, black-and-white E
Ink, one vacation, local unauthenticated configuration, local USB recovery,
signed local-network application updates and optional MQTT/Home Assistant
integration. Grayscale, live flight data, multiple vacations, history,
authentication and configuration import/export are outside the current
prototype.
