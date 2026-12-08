"""Cooperative MicroPython runtime for the appliance.

This module deliberately contains no board pins, display waveforms, or network
library imports.  Those details belong to injected platform adapters once the
exact CrowPanel revision and wiring have been verified.
"""

try:
    import utime as _time
except ImportError:  # pragma: no cover - desktop test fallback
    import time as _time

try:
    import sys as _sys
except ImportError:  # pragma: no cover
    _sys = None

from firmware.app import ApplicationController
from firmware.display import compose_recovery_display, visible_display_model
from firmware.time_service import TimeUnavailable
from firmware.runtime_log import write as log


def _ticks_ms():
    ticks = getattr(_time, "ticks_ms", None)
    if ticks is not None:
        return ticks()
    return int(_time.monotonic() * 1000)


def _sleep_ms(value):
    sleep_ms = getattr(_time, "sleep_ms", None)
    if sleep_ms is not None:
        sleep_ms(value)
    else:  # pragma: no cover - only used by the desktop fallback loop
        _time.sleep(value / 1000.0)


class FirmwareRuntime:
    """Own the small cooperative service loop used on the device.

    Adapters are intentionally duck-typed.  Optional adapters may implement
    ``poll(now_ms)``, while display and motion adapters implement ``render``
    and ``start``/``poll`` respectively.  Motion must never expose a blocking
    multi-step operation to this loop. The default 5 ms loop cadence keeps
    motion polling responsive; Wi-Fi and MQTT housekeeping is independently
    throttled by ``service_interval_ms``.
    """

    BOOT_IP_DISPLAY_MS = 15 * 1000
    TRIP_PROMPT_TOGGLE_MS = 10 * 1000

    def __init__(
        self,
        controller,
        time_service,
        network=None,
        mqtt=None,
        http=None,
        display=None,
        motion=None,
        application=None,
        service_interval_ms=100,
    ):
        self.controller = controller
        self.application = application or controller
        self.time_service = time_service
        self.network = network
        self.mqtt = mqtt
        self.http = http
        self.display = display
        self.motion = motion
        self.service_interval_ms = service_interval_ms
        self.ready = False
        self.last_error = None
        self.last_time = None
        self._last_display = None
        self._motion_active = False
        self._motion_started_at = None
        self._last_state = None
        self._time_fault = False
        self._last_network_poll = None
        self._last_mqtt_poll = None
        self._last_http_poll = None
        self._last_time_poll = None
        self._boot_started_ms = None
        self._startup_ip_overlay = None
        self._display_deferred = False
        self._trip_prompt_state = None
        self._trip_prompt_mode = "artwork"
        self._trip_prompt_next_toggle_ms = None
        self._trip_prompt_toggle_pending = False

    def _poll(self, adapter, now_ms):
        if adapter is not None and hasattr(adapter, "poll"):
            adapter.poll(now_ms)

    def _safe_poll(self, adapter, now_ms):
        try:
            self._poll(adapter, now_ms)
        except Exception as error:
            self._set_fault(error, type(adapter).__name__ if adapter is not None else "service")

    def _poll_service(self, adapter, now_ms, last_poll):
        if last_poll is None or now_ms - last_poll >= self.service_interval_ms:
            self._safe_poll(adapter, now_ms)
            return now_ms
        return last_poll

    def _set_fault(self, error, source="runtime"):
        self.last_error = source + ": " + str(error)
        self.controller.record_fault(self.last_error)
        print("FAULT: " + self.last_error)
        log("FAULT: " + self.last_error)
        if _sys is not None and hasattr(_sys, "print_exception"):
            _sys.print_exception(error)

    def _poll_motion(self, now_ms, allow_start=True):
        """Advance an active move and optionally start a pending move.

        Finishing a move that was already started is safe during recovery.
        Starting a new automatic move is not: it must wait until the runtime
        has obtained valid local time again.
        """
        if self.motion is None:
            return
        if not self._motion_active and getattr(self.motion, "maintenance_active", False):
            try:
                self.motion.poll(now_ms)
            except Exception as error:
                self._set_fault(error, "motion")
            return
        if self._motion_active:
            try:
                done = self.motion.poll(now_ms)
            except Exception as error:
                self._motion_active = False
                self._motion_started_at = None
                # The move may have advanced zero or many steps. Requeue a
                # collective home/reconcile request rather than assuming the
                # open-loop physical position is still known.
                self.controller.requeue_motion()
                self._set_fault(error, "motion")
                return
            if done:
                self._motion_active = False
                self._motion_started_at = None
            return
        if not allow_start:
            return
        if not self.controller.snapshot()["motion_pending"]:
            return
        if not getattr(self.motion, "available", True):
            return
        request = self.controller.take_motion_request()
        try:
            self.motion.start(request, now_ms)
            self._motion_active = True
            self._motion_started_at = now_ms
        except Exception as error:
            self.controller.requeue_motion()
            self._set_fault(error, "motion")

    def _motion_busy(self):
        return self._motion_active or bool(
            self.motion is not None and getattr(self.motion, "maintenance_active", False)
        )

    def _update_trip_prompt(self, now_ms, motion_busy):
        state = self.controller.snapshot().get("state")
        if state not in ("unplanned", "completed"):
            changed = self._trip_prompt_state is not None
            self._trip_prompt_state = None
            self._trip_prompt_mode = "artwork"
            self._trip_prompt_next_toggle_ms = None
            self._trip_prompt_toggle_pending = False
            return changed
        if state != self._trip_prompt_state:
            self._trip_prompt_state = state
            self._trip_prompt_mode = "artwork"
            self._trip_prompt_next_toggle_ms = now_ms + self.TRIP_PROMPT_TOGGLE_MS
            self._trip_prompt_toggle_pending = False
            return True
        if self._trip_prompt_next_toggle_ms is not None and now_ms >= self._trip_prompt_next_toggle_ms:
            self._trip_prompt_toggle_pending = True
            self._trip_prompt_next_toggle_ms = now_ms + self.TRIP_PROMPT_TOGGLE_MS
        if self._trip_prompt_toggle_pending and not motion_busy:
            self._trip_prompt_mode = "qr" if self._trip_prompt_mode == "artwork" else "artwork"
            self._trip_prompt_toggle_pending = False
            return True
        return False

    def _render_if_changed(self, startup_ip=None):
        if self.display is None:
            return
        model = self.controller.display_snapshot()
        if model.get("state") in ("unplanned", "completed"):
            model["content"]["trip_prompt_mode"] = self._trip_prompt_mode
        if startup_ip:
            model["content"]["device_ip"] = startup_ip
        visible_model = visible_display_model(model)
        force = self.controller.take_display_refresh_request()
        if visible_model == self._last_display and not force:
            return
        if force and hasattr(self.display, "force_refresh"):
            self.display.force_refresh()
        self.display.render(model)
        self._last_display = visible_model

    def _render_recovery_if_changed(self):
        if self.display is None or self._motion_busy():
            return
        network_status = self.network.status() if self.network and hasattr(self.network, "status") else {}
        time_status = self.time_service.status() if hasattr(self.time_service, "status") else {}
        startup_ip = None
        if self._boot_started_ms is not None and _ticks_ms() - self._boot_started_ms < self.BOOT_IP_DISPLAY_MS:
            startup_ip = network_status.get("ip")
        model = compose_recovery_display(
            network_status.get("recovery_ap", False),
            network_status.get("recovery_ssid"),
            network_status.get("recovery_url"),
            network_status.get("state", "connecting"),
            time_status.get("last_error"),
            startup_ip,
        )
        visible_model = visible_display_model(model)
        if visible_model == self._last_display:
            return
        self.display.render(model)
        self._last_display = visible_model

    def step(self, now_ms=None):
        """Run one bounded service iteration and return runtime diagnostics."""
        if now_ms is None:
            now_ms = _ticks_ms()
        if self._boot_started_ms is None:
            self._boot_started_ms = now_ms

        # These calls must remain short and non-blocking.  In particular, a
        # long motor move must not prevent MQTT or Wi-Fi housekeeping.
        self._last_network_poll = self._poll_service(self.network, now_ms, self._last_network_poll)
        self._last_mqtt_poll = self._poll_service(self.mqtt, now_ms, self._last_mqtt_poll)
        self._last_http_poll = self._poll_service(self.http, now_ms, self._last_http_poll)
        self._last_time_poll = self._poll_service(self.time_service, now_ms, self._last_time_poll)

        try:
            current = self.time_service.now()
        except TimeUnavailable as error:
            self.ready = False
            self.last_time = None
            self._time_fault = True
            self._set_fault(error)
            # Complete an already-started move, but do not turn the
            # controller's pending startup/automatic request into motion
            # while time is unavailable.
            self._poll_motion(now_ms, allow_start=False)
            try:
                self._render_recovery_if_changed()
            except Exception as render_error:
                self._set_fault(render_error, "recovery-display")
            return self.status()

        time_changed = current != self.last_time
        self.ready = True
        self.last_time = current
        if self._time_fault:
            if hasattr(self.controller, "clear_fault"):
                self.controller.clear_fault()
            self._time_fault = False
            self.last_error = None
        display_refresh_pending = self.controller.snapshot().get("display_refresh_pending", False)
        if time_changed:
            self.application.set_now(current)
        startup_ip_changed = False
        boot_window_active = self._boot_started_ms is not None and now_ms - self._boot_started_ms < self.BOOT_IP_DISPLAY_MS
        motion_busy = self._motion_busy()
        if self._startup_ip_overlay is None and boot_window_active and not motion_busy:
            network_status = self.network.status() if self.network and hasattr(self.network, "status") else {}
            startup_ip = network_status.get("ip")
            if startup_ip:
                self._startup_ip_overlay = startup_ip
                startup_ip_changed = True
        elif self._startup_ip_overlay is not None and not boot_window_active and not motion_busy:
            self._startup_ip_overlay = None
            startup_ip_changed = True
        startup_ip = self._startup_ip_overlay
        motion_busy = self._motion_busy()
        trip_prompt_changed = self._update_trip_prompt(now_ms, motion_busy)
        display_needs_attention = time_changed or display_refresh_pending or startup_ip_changed or trip_prompt_changed or self._display_deferred
        if display_needs_attention and motion_busy:
            self._display_deferred = True
        elif display_needs_attention:
            # A panel update may block for a significant fraction of a
            # second; only render when the visible minute actually changes.
            try:
                self._render_if_changed(startup_ip)
                self._display_deferred = False
            except Exception as error:
                self._set_fault(error, "display")
        self._poll_motion(now_ms)

        snapshot = self.controller.snapshot()
        self._last_state = snapshot["state"]
        return self.status()

    def status(self):
        return {
            "ready": self.ready,
            "time": self.last_time,
            "motion_active": self._motion_active,
            "motion_started_at": self._motion_started_at,
            "fault": self.last_error,
            "state": self._last_state,
        }

    def run_forever(self, interval_ms=1):
        """Run the fast loop; adapters remain responsible for I/O bounds."""
        while True:
            try:
                self.step()
            except Exception as error:
                self._set_fault(error)
                _sleep_ms(1000)
            _sleep_ms(interval_ms)


def build_runtime(now, vacation=None, settings=None, time_service=None, **adapters):
    """Build an injected runtime for a board entry point or desktop harness."""
    controller = ApplicationController(now, vacation=vacation, settings=settings)
    if time_service is None:
        raise ValueError("time_service is required")
    return FirmwareRuntime(controller, time_service, **adapters)
