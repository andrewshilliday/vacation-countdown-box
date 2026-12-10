"""Small, recoverable configuration storage for desktop and MicroPython."""

import os

try:
    import ujson as json
except ImportError:  # pragma: no cover - exercised by MicroPython instead
    import json

from firmware.config import validate_settings, validate_vacation
from firmware.config import CHARACTER_IDS, DEFAULT_CHARACTER_ORDER
from firmware.motion import DEFAULT_STEPS_PER_REVOLUTION, default_calibration


class StorageError(RuntimeError):
    pass


def validate_calibration(value):
    if not isinstance(value, dict):
        raise StorageError("calibration must be an object")
    normalized = {}
    for drum in ("drum_0", "drum_1", "drum_2"):
        calibration = value.get(drum, default_calibration())
        if not isinstance(calibration, dict):
            raise StorageError(drum + " calibration must be an object")
        order = calibration.get("character_order", list(DEFAULT_CHARACTER_ORDER))
        if not isinstance(order, list) or len(order) != len(CHARACTER_IDS) or set(order) != set(CHARACTER_IDS):
            raise StorageError(drum + " character order must contain each character exactly once")
        reference = calibration.get("reference_character", "blank")
        if reference not in CHARACTER_IDS:
            raise StorageError(drum + " reference character is invalid")
        revolution = calibration.get("steps_per_revolution", DEFAULT_STEPS_PER_REVOLUTION)
        if revolution is not None and (isinstance(revolution, bool) or not isinstance(revolution, int) or revolution <= 0):
            raise StorageError(drum + " steps_per_revolution must be a positive integer or null")
        offset = calibration.get("signed_offset_steps", 0)
        limit = calibration.get("homing_limit_steps", 8192)
        interval = calibration.get("step_interval_ms", 5)
        reverse_direction = calibration.get("reverse_direction", False)
        idle_position = calibration.get("idle_position_steps")
        positions = calibration.get("character_positions") or {character: None for character in CHARACTER_IDS}
        if not isinstance(positions, dict) or set(positions) != set(CHARACTER_IDS):
            raise StorageError(drum + " character positions must contain every character")
        normalized_positions = {}
        for character in CHARACTER_IDS:
            position = positions[character]
            if position is not None and (isinstance(position, bool) or not isinstance(position, int)):
                raise StorageError(drum + " character positions must be integers or null")
            normalized_positions[character] = position % revolution if position is not None and revolution else position
        labels = calibration.get("character_labels") or {character: character for character in CHARACTER_IDS}
        if not isinstance(labels, dict) or set(labels) != set(CHARACTER_IDS):
            raise StorageError(drum + " character labels must contain every character")
        normalized_labels = {}
        for character in CHARACTER_IDS:
            label = labels[character]
            if not isinstance(label, str) or not label.strip() or len(label.strip()) > 32:
                raise StorageError(drum + " character labels must be non-empty text of 32 characters or fewer")
            normalized_labels[character] = label.strip()
        if isinstance(offset, bool) or not isinstance(offset, int):
            raise StorageError(drum + " signed_offset_steps must be an integer")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise StorageError(drum + " homing_limit_steps must be positive")
        if isinstance(interval, bool) or not isinstance(interval, int) or interval <= 0:
            raise StorageError(drum + " step_interval_ms must be positive")
        if not isinstance(reverse_direction, bool):
            raise StorageError(drum + " reverse_direction must be true or false")
        if idle_position is not None and (isinstance(idle_position, bool) or not isinstance(idle_position, int)):
            raise StorageError(drum + " idle_position_steps must be an integer or null")
        normalized[drum] = {
            "character_order": list(order),
            "reference_character": reference,
            "signed_offset_steps": offset,
            "steps_per_revolution": revolution,
            "homing_limit_steps": limit,
            "step_interval_ms": interval,
            "reverse_direction": reverse_direction,
            "idle_position_steps": idle_position % revolution if idle_position is not None and revolution else idle_position,
            "character_positions": normalized_positions,
            "character_labels": normalized_labels,
        }
    return normalized


class ConfigurationStore:
    """Persist only validated application configuration, never credentials."""

    VERSION = 1

    def __init__(self, path):
        self.path = path
        self.temp_path = path + ".tmp"

    def load(self):
        try:
            with open(self.path, "r") as handle:
                value = json.loads(handle.read())
        except OSError:
            return {"vacation": None, "settings": validate_settings({})}
        except (TypeError, ValueError) as error:
            raise StorageError("configuration is unreadable: " + str(error))

        if not isinstance(value, dict) or value.get("version") != self.VERSION:
            raise StorageError("unsupported configuration version")
        try:
            return {
                "vacation": validate_vacation(value.get("vacation")),
                "settings": validate_settings(value.get("settings")),
            }
        except (TypeError, ValueError) as error:
            raise StorageError("configuration is invalid: " + str(error))

    def save(self, vacation, settings):
        normalized = {
            "version": self.VERSION,
            "vacation": validate_vacation(vacation),
            "settings": validate_settings(settings),
        }
        try:
            with open(self.temp_path, "w") as handle:
                handle.write(json.dumps(normalized))
            if hasattr(os, "replace"):
                os.replace(self.temp_path, self.path)
            else:  # MicroPython ports commonly expose rename rather than replace.
                try:
                    os.remove(self.path)
                except OSError:
                    pass
                os.rename(self.temp_path, self.path)
        except OSError as error:
            raise StorageError("configuration could not be saved: " + str(error))
        return {"vacation": normalized["vacation"], "settings": normalized["settings"]}


def load_controller(store, now):
    """Create a controller from storage, keeping validation in one path."""
    from firmware.app import ApplicationController

    value = store.load()
    return ApplicationController(now, value["vacation"], value["settings"])


class MaintenanceStore:
    VERSION = 1

    def __init__(self, path):
        self.path = path
        self.temp_path = path + ".tmp"

    def load(self):
        try:
            with open(self.path, "r") as handle:
                value = json.loads(handle.read())
        except OSError:
            return {"calibration": validate_calibration({})}
        except (TypeError, ValueError) as error:
            raise StorageError("maintenance data is unreadable: " + str(error))
        if not isinstance(value, dict) or value.get("version") != self.VERSION:
            raise StorageError("unsupported maintenance data version")
        return {"calibration": validate_calibration(value.get("calibration"))}

    def save_calibration(self, calibration):
        normalized = {"version": self.VERSION, "calibration": validate_calibration(calibration)}
        try:
            with open(self.temp_path, "w") as handle:
                handle.write(json.dumps(normalized))
            if hasattr(os, "replace"):
                os.replace(self.temp_path, self.path)
            else:
                try:
                    os.remove(self.path)
                except OSError:
                    pass
                os.rename(self.temp_path, self.path)
        except OSError as error:
            raise StorageError("maintenance data could not be saved: " + str(error))
        return {"calibration": normalized["calibration"]}


class TimeStore:
    """Persist the last manually supplied UTC epoch as an offline fallback."""

    def __init__(self, path):
        self.path = path
        self.temp_path = path + ".tmp"

    def load(self):
        try:
            with open(self.path, "r") as handle:
                value = json.loads(handle.read())
            epoch = value.get("epoch") if isinstance(value, dict) else None
            if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 1704067200:
                return None
            return epoch
        except (OSError, TypeError, ValueError):
            return None

    def save(self, epoch):
        if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 1704067200:
            raise StorageError("manual time must be a valid UTC epoch")
        with open(self.temp_path, "w") as handle:
            handle.write(json.dumps({"epoch": epoch}))
        if hasattr(os, "replace"):
            os.replace(self.temp_path, self.path)
        else:
            try:
                os.remove(self.path)
            except OSError:
                pass
            os.rename(self.temp_path, self.path)
        return {"epoch": epoch}
