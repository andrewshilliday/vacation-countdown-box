# Development plan

## Completed desktop phase

The portable countdown and configuration rules, atomic persistence path, fake clock and motion adapters, display model, bitmap font pipeline, artwork catalog, simulator, settings UI, and transport-neutral MQTT adapter are implemented and covered by desktop tests. The simulator provides the practical development loop while hardware is disconnected.

## Display bring-up — complete for the current scope

The 792 × 272 black-and-white E Ink renderer, bundled bitmap assets, and CrowPanel display boundary are implemented. The assembled 5.79-inch panel has been checked for orientation and black/white output. Grayscale remains out of scope.

## Next phase — hardware integration

1. Verify the exact ESP32/MCP23017 wiring and power arrangement without energizing an unreviewed circuit.
2. Bring up one unloaded motor and Hall sensor at a conservative speed.
3. Measure the actual steps per drum revolution and calibrate each drum's Hall-relative character positions from Settings.
4. Add the device Wi-Fi/time adapter and verify restart, loss, recovery, and invalid-time behavior.
5. Extend to all three mechanisms only after one mechanism is repeatable and bounded.

The runtime must keep network servicing separate from motor stepping and E Ink refreshes. Coils must be released at rest, homing must be bounded, and failed movement must leave the physical position unknown until recovery.

## Follow-up work

- Complete physical movement, homing, calibration, and fault-recovery tests.
- Verify the local HTTP adapter on MicroPython and keep it on the same application transaction path as MQTT.
- Expand Home Assistant discovery, lifecycle events, command handling, and artwork transfer after the core appliance is reliable.
- Review OTA only if it becomes useful; it is currently deferred.

## Deferred scope

Grayscale E Ink, cloud integrations, full timezone database support, live flight data, configuration import/export, authentication, history, multiple vacations, and persistent manual modes remain outside the prototype scope.

Record physical measurements and test results separately from desktop simulation results. Do not treat a passing desktop test as hardware validation.
