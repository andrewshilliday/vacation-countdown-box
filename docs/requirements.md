# Software Requirements Specification

**Product:** Vacation Countdown  
**Baseline:** 0.1 — consolidated discussion, 2026-12-01  
**Scope:** authoritative prototype behavior. This replaces the earlier conversational requirement lists; identifiers here define the current system.

## 1. Purpose and scope

A simple appliance for configuring one upcoming vacation and watching the mechanical countdown. The CrowPanel ESP32-S3 is the sole controller. Home Assistant is optional; the device stores its own configuration and works without a broker. Normal countdown operation requires Wi-Fi and valid time. The web UI is local, mobile-friendly and unauthenticated.

## 2. Vacation configuration and lifecycle

| ID | Requirement |
|---|---|
| VAC-01 | Store at most one vacation configuration; no vacation queue or historical archive. Allow it to be replaced or explicitly cleared. |
| VAC-02 | A configured vacation requires a destination, departure date, departure time and positive whole-number duration in days. Duration has no default. |
| VAC-03 | Support optional subtitle, destination artwork, transportation information and status override. |
| VAC-04 | Support three transportation information modes: Flight (optional origin/destination airport codes and flight number), Custom (heading and freeform text across the combined route/flight region), and None (omit the region and redistribute space). |
| VAC-05 | Persist vacation data and artwork locally across restarts. Validate and apply vacation changes together; web and MQTT share the same validation. |
| VAC-06 | Determine the vacation state from current valid local time, the departure instant and duration. |
| VAC-07 | Before departure, display remaining days and the Classic Departures template. At departure, transition directly to active-vacation characters, not a sustained 000. |
| VAC-08 | During the active vacation, display the pictograph character on all three drums statically; no daily shuffle or automatic daily animation. Keep the Classic Departures template, destination/artwork and travel information, with vacation status. |
| VAC-09 | At departure local date + duration calendar days, at the same local time, transition to the unplanned presentation. The completed configuration may be retained for convenience but shall not act as an upcoming trip. |
| VAC-10 | In the unplanned state, show three blank flaps and an invitation to plan a trip, retaining the Classic Departures visual language. |
| VAC-11 | The active vacation uses the calibrated pictograph character on each drum. The physical pictograph artwork is not interpreted by software. |

State examples: unplanned → scheduled → active → completed/unplanned. Clearing or replacing the single configuration is allowed at any time. A completed trip is not a history feature.

## 3. Countdown and time

| ID | Requirement |
|---|---|
| CNT-01 | Automatically display days until departure as three digits with leading zeros (e.g. 007). |
| CNT-02 | Countdown transitions occur daily at the configured local departure time, not at midnight or a separate configurable update time. |
| CNT-03 | Respect the configured time zone and local daylight-saving transitions. |
| CNT-04 | Recalculate immediately on a valid vacation change or restoration of valid time. Do not replay missed days. |
| CNT-05 | Do not trigger a new automatic mechanical animation if the target three-character tuple is unchanged, except startup homing. |
| CNT-06 | Normal operation requires connected Wi-Fi and valid time; otherwise enter Wi-Fi/time setup or recovery and do not compute an unreliable countdown. |
| CNT-07 | Automatically synchronize time over the network and periodically maintain clock validity. MQTT/HA availability shall not be required. |

Example: depart June 18 at 16:30 local; at June 15 16:30 display 003, June 16 16:30 display 002, June 17 16:30 display 001; at June 18 16:30 show the configured active symbols. Seven-day trip ends June 25 at 16:30 local.

## 4. Mechanical display and homing

| ID | Requirement |
|---|---|
| MOT-01 | Independently drive three 12-position split-flap mechanisms, each with a stepper driver and digital Hall sensor. |
| MOT-02 | Support digits 0–9, a blank, and one pictograph position per drum. The physical sequence is configurable and the pictograph artwork is not interpreted by software. |
| MOT-03 | Use the Hall activation edge as the repeatable physical reference. If already active, leave the active region and seek the next activation edge. No magnetic threshold or signal characterization. |
| MOT-04 | Home all three mechanisms on startup and, when enabled by the persisted device setting, whenever the automatic target changes (including lifecycle changes); then advance to the desired characters. Even unchanged individual characters participate in a homed update. |
| MOT-05 | When automatic pre-update homing is enabled, provide an intentional audible mechanical cycle by homing/reconciling each drum before its target. The installed motor travel and sound are verified during commissioning. |
| MOT-06 | Use forward-only motion; support signed alignment offsets without reversing the mechanism. |
| MOT-07 | Support simultaneous, staggered and sequential animations; staggered is the default, with configurable delay. Persist animation settings. |
| MOT-08 | Allow a manual collective mechanical refresh/homing that restores the current automatic target. |
| MOT-09 | Bound reference search travel and stop/report a failure; de-energize motors when stationary or stopped on fault. |
| MOT-10 | Support per-drum reference character, alignment offset, character order, steps-per-revolution, motor speed and direction settings, with an apply-to-all convenience action. |
| MOT-11 | Mechanism control shall handle arbitrary installed character combinations, including blanks and special positions, without interpreting their visual artwork. |
| MOT-12 | Provide a persisted setting to home before each automatic update or move directly when all drums have a known homed position. Startup homing and explicit collective homing always remain available. |
| MOT-13 | Provide a persisted setting to skip automatic startup homing; when startup homing is skipped, the first later automatic move must home before moving from an unknown physical position. |

## 5. E Ink

| ID | Requirement |
|---|---|
| EPD-01 | Render the approved predefined Classic Departures layout at native 792 × 272 landscape resolution. Preserve NEXT DEPARTURE branding and airport visual style in every vacation state. |
| EPD-02 | Use pure black and white with high-contrast primary text. Grayscale is outside the prototype. |
| EPD-03 | Display destination, optional subtitle, departure date, local departure time, destination artwork and applicable transportation information. Departure date/time must match the countdown configuration. |
| EPD-04 | Support built-in destination icons and user-uploaded artwork converted to the supported palette. Icons are independent of transportation mode. |
| EPD-05 | Fit text within its regions and gracefully omit missing optional fields. |
| EPD-06 | Provide decorative automatic status text with an optional user override; not live flight status. |
| EPD-07 | Provide an accurate browser preview of the final display palette and layout. |
| EPD-08 | Refresh when visible content changes or on manual request; persist artwork and configuration. Automatic rendering and lifecycle updates shall not require an active browser, external art service or Home Assistant. |
| EPD-09 | Provide an E Ink diagnostic test pattern. |

See [display design](display-design.md) for visual specifications.

## 6. Web interface and connectivity

| ID | Requirement |
|---|---|
| WEB-01 | Host a responsive local web interface on the ESP32, usable on desktop and mobile. No cloud service or dedicated phone application. |
| WEB-02 | Provide Home/configuration, Clock face, and Settings pages. Settings includes device settings, Wi-Fi, manual clock fallback, motion readiness, animation and calibration controls. |
| WEB-03 | Allow IP access and `http://vacation-countdown.local` where mDNS is supported by the network/platform. |
| WEB-04 | No user accounts or application password protection. Local-network use only. |
| WEB-05 | Provide live preview and a single validated Set Next Departure/save operation. Show current configuration, device status and basic hardware faults. |
| WEB-06 | Provide Wi-Fi, time zone, MQTT, animation and per-drum motor configuration, including startup and automatic pre-update homing behavior; support clearing a vacation. |
| WEB-07 | Allow configuration access when normal operation is unavailable; do not require a working MQTT broker. |
| NET-01 | On first boot or failed Wi-Fi setup, expose a temporary Wi-Fi configuration access point; automatically reconnect/retry. |
| NET-02 | With Wi-Fi and valid time, enter normal operation; otherwise enter setup/recovery. No battery-backed RTC, offline countdown estimation or missed-animation replay. |
| NET-03 | When the setup AP is active, show its SSID, settings URL and QR codes on the E Ink display. |

## 7. Home Assistant / MQTT

| ID | Requirement |
|---|---|
| MQTT-01 | Full bidirectional MQTT integration with configurable broker, automatic Home Assistant discovery and one grouped device named Vacation Countdown. |
| MQTT-02 | The ESP32 is authoritative. Local and MQTT updates share application validation and persistence; report updated state to both interfaces. |
| MQTT-03 | Expose countdown, vacation information/state, device availability and basic hardware status. |
| MQTT-04 | Allow remote updates to vacation fields, artwork, transportation, animation settings and supported application settings; allow atomic whole-vacation updates. |
| MQTT-05 | Expose supported maintenance actions: collective homing/refresh, character testing, E Ink refresh/test, clock sync and restart. Do not reintroduce manual operating modes or individual homing. |
| MQTT-06 | Publish useful events including countdown change, departure reached, vacation completed, animation start/completion, calibration result and faults. |
| MQTT-07 | Publish availability, reconnect automatically and avoid replaying retained action commands. Never publish network credentials. |
| MQTT-08 | Broker loss shall not prevent normal operation with Wi-Fi and valid time. |

## 8. Maintenance, persistence and software updates

| ID | Requirement |
|---|---|
| MNT-01 | Provide collective homing and a separate per-drum calibration workflow. Homing establishes the Hall reference; calibration records the visible character at measured positions relative to home, with nominal 1/12-revolution seeding and independent fine tuning. |
| MNT-02 | Provide a way to measure steps between Hall activation edges and configure the revolution step count; no live Hall readout, threshold calibration or statistical analysis. |
| MNT-03 | From Settings, provide per-drum calibration controls to home, advance, move to a recorded character, record the currently visible character, and run a non-persistent simultaneous position test over selected drums with a configurable pause between recorded positions; restore current automatic presentation after maintenance. Do not create a persistent maintenance mode. |
| MNT-04 | Provide serial USB diagnostic logging and basic web/MQTT fault reporting. No web log viewer or historical stats. |
| MNT-05 | Support motor speed and animation tuning, E Ink diagnostic refresh and restart. |
| SYS-01 | Persist vacation, artwork, device settings and calibration across restart; protect writes against interrupted updates. |
| SYS-02 | Use USB for firmware updates and signed local-network application packages during the prototype. |
| SYS-03 | USB and application-package updates must preserve stored configuration, artwork and calibration; do not erase device data as part of normal update instructions. |
| SYS-04 | Maintain modular, testable software; keep web/MQTT responsive during mechanical motion, bound hardware operations and isolate/report component faults. |
| SYS-05 | De-energize stationary motors and avoid unnecessary E Ink refreshes. |

## 9. Explicit non-goals

Multiple vacations or history; separate daily update time; optional departure time; freeform graphical layout editor; password protection; battery-backed RTC and offline time reconstruction; live Hall state monitoring; sensor threshold characterization; historical stats/web logs; persistent manual/maintenance modes; countdown suspension; daily active-trip shuffle; individual calibration initiation; configuration export/import; factory reset; live flight tracking or calendar import. Prior suggestions for these are superseded.

## 10. Prototype decisions

The following choices are current prototype decisions. Values exposed in Settings remain configurable:

- Use the configurable character IDs `0`–`9`, `blank`, and `pictograph`; do not interpret the pictograph artwork in software.
- Reject vacations requiring more than 999 displayed days. Never silently wrap or misrepresent a number.
- Use staggered motor animation with a 200 ms start delay parameter by default. Use 5 ms motor stepping and 2,048 full steps per Hall cycle as the starting values for the current 1:1 configuration, then store per-drum measured values in Settings. Keep motor speed, homing bound, physical character order, and per-character positions editable through calibration.
- Home on startup and before automatic target changes by default. Allow experienced users to disable pre-update homing after the drums have been homed and calibrated; direct updates must never be attempted from an unknown physical position.
- Use black-and-white E Ink only.
- Use Barlow Condensed for the Classic Departures display and IBM Plex Mono for flight and other structured travel information.
- Use generous input-safety limits separate from display-fit limits. Measure text using the selected font, choose the largest available size that fits its approved region, and apply an ellipsis at the smallest size when necessary. Do not reject ordinary destination or travel text solely because of character count.
- Support `America/New_York` only in the prototype. Keep the timezone behind a provider boundary so an open-source version can later add an IANA timezone database or additional supported zones. Implement New York daylight-saving rules in the initial MicroPython time provider.
- Show the setup/recovery presentation when valid time is unavailable; do not compute or animate an unreliable countdown.
- User-uploaded artwork is supported as a bounded 1-bit bitmap upload.

Motor characteristics, installed sticker order and per-drum calibration values are commissioning data stored through Settings. See the hardware and display documents for the fixed wiring and rendering specifications.
