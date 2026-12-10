import pytest

from firmware.config import DEFAULT_CHARACTER_ORDER, ValidationError, parse_manual_target, validate_settings, validate_vacation
from firmware.app import ApplicationController
from firmware.countdown import ACTIVE, COMPLETED, SCHEDULED, evaluate, target_for, lifecycle, days_until_departure
from firmware.display import (
    DATA_FONT,
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    PRIMARY_FONT,
    compose_display,
    display_model,
    fit_text,
    preview_changed,
)
from firmware.motion import DEFAULT_MOTOR_STEP_INTERVAL_MS, DEFAULT_STEPS_PER_REVOLUTION, FakeDrum, default_calibration, home_drum, reconcile_targets, seed_character_positions, target_steps
from firmware.storage import StorageError, validate_calibration
from tools.preview import build_preview_html, svg_preview


def test_manual_target_parser_supports_digits_blank_and_pictograph():
    assert parse_manual_target("426") == ("4", "2", "6")
    assert parse_manual_target("4 2") == ("4", "blank", "2")
    assert parse_manual_target("45*") == ("4", "5", "pictograph")


def test_airport_validation_does_not_require_str_isalnum():
    trip = vacation(transportation={"mode": "flight", "origin": "PHL", "destination": "FCO", "flight_number": "AA 718"})
    assert validate_vacation(trip)["transportation"]["origin"] == "PHL"


def test_default_calibration_uses_installed_character_order():
    assert tuple(default_calibration()["character_order"]) == DEFAULT_CHARACTER_ORDER
    assert default_calibration()["reverse_direction"] is False


def vacation(**overrides):
    value = {
        "destination": "Rome",
        "departure_date": "2027-06-18",
        "departure_time": "16:30",
        "duration_days": 7,
    }
    value.update(overrides)
    return value


def now(date, time):
    return {"date": date, "time": time}


def test_countdown_changes_at_departure_time_with_leading_zeroes():
    trip = vacation()
    assert days_until_departure(trip, now("2027-06-17", "16:29")) == 2
    assert target_for(trip, now("2027-06-17", "16:29")) == ("0", "0", "2")
    assert days_until_departure(trip, now("2027-06-17", "16:30")) == 1
    assert target_for(trip, now("2027-06-17", "16:30")) == ("0", "0", "1")


def test_evaluate_returns_one_consistent_snapshot():
    snapshot = evaluate(vacation(), now("2027-06-17", "16:29"))
    assert snapshot == {
        "state": SCHEDULED,
        "days_until_departure": 2,
        "target": ("0", "0", "2"),
    }


def test_unplanned_snapshot_has_blank_target():
    assert evaluate(None, now("2027-06-17", "16:29")) == {
        "state": "unplanned",
        "days_until_departure": None,
        "target": ("blank", "blank", "blank"),
    }


def test_now_values_are_validated_like_departure_values():
    with pytest.raises(ValueError):
        lifecycle(vacation(), now("2027-02-29", "16:30"))


def test_prototype_supports_new_york_timezone_only():
    assert validate_settings({"timezone": "America/New_York"})["timezone"] == "America/New_York"
    with pytest.raises(ValidationError, match="only America/New_York"):
        validate_settings({"timezone": "Europe/London"})


def test_lifecycle_boundaries_and_duration():
    trip = vacation()
    assert lifecycle(trip, now("2027-06-18", "16:29")) == SCHEDULED
    assert lifecycle(trip, now("2027-06-18", "16:30")) == ACTIVE
    assert lifecycle(trip, now("2027-06-25", "16:29")) == ACTIVE
    assert lifecycle(trip, now("2027-06-25", "16:30")) == COMPLETED
    assert target_for(trip, now("2027-06-25", "16:30")) == ("blank", "blank", "blank")


def test_leap_day_is_counted_by_calendar_date():
    trip = vacation(departure_date="2028-02-29")
    assert days_until_departure(trip, now("2028-02-28", "16:30")) == 1


def test_active_vacation_targets_the_pictograph_on_all_drums():
    assert target_for(vacation(), now("2027-06-18", "16:30")) == ("pictograph",) * 3


def test_validation_rejects_invalid_required_data_and_horizon():
    with pytest.raises(ValidationError):
        validate_vacation(vacation(destination=""))
    with pytest.raises(ValidationError):
        validate_vacation(vacation(duration_days=0))
    with pytest.raises(ValidationError):
        validate_vacation(vacation(destination="A" * 81))
    with pytest.raises(ValidationError):
        validate_vacation(vacation(departure_date="2027-02-29"))


def test_artwork_descriptor_is_validated_separately_from_binary_asset():
    value = validate_vacation(vacation(artwork={"kind": "uploaded", "format": "pbm", "width": 203, "height": 128}))
    assert value["artwork"]["kind"] == "uploaded"
    with pytest.raises(ValidationError):
        validate_vacation(vacation(artwork={"kind": "uploaded", "format": "png", "width": 203, "height": 128}))


def test_settings_have_prototype_defaults():
    assert validate_settings({}) == {
        "timezone": "America/New_York",
        "hostname": "vacation-countdown",
        "time_format": "24h",
        "home_before_update": True,
        "home_on_startup": True,
        "animation": {"style": "staggered", "stagger_ms": 200},
    }
    assert validate_settings({"time_format": "12h"})["time_format"] == "12h"
    assert validate_settings({"home_before_update": False})["home_before_update"] is False
    with pytest.raises(ValidationError):
        validate_settings({"home_before_update": "false"})
    with pytest.raises(ValidationError):
        validate_settings({"time_format": "iso"})


def test_current_motor_configuration_uses_measured_revolution():
    assert default_calibration()["steps_per_revolution"] == DEFAULT_STEPS_PER_REVOLUTION == 2048
    assert default_calibration()["step_interval_ms"] == DEFAULT_MOTOR_STEP_INTERVAL_MS == 5


def test_motion_homes_from_active_hall_region_and_releases_coils():
    drum = FakeDrum(steps_per_revolution=32, reference_step=8)
    drum.position = 8
    calibration = default_calibration()
    calibration["homing_limit_steps"] = 40
    assert home_drum(drum, calibration) == 32
    assert drum.hall_active()
    assert drum.released


def test_motion_has_bounded_failure_and_parameterized_mapping():
    drum = FakeDrum(steps_per_revolution=32, reference_step=8, active_width=0)
    calibration = default_calibration()
    calibration["homing_limit_steps"] = 5
    with pytest.raises(RuntimeError):
        home_drum(drum, calibration)
    assert drum.released
    calibration["steps_per_revolution"] = 160
    assert target_steps(calibration, "pictograph") == 13


def test_motion_rejects_hall_sensor_stuck_active():
    drum = FakeDrum(steps_per_revolution=32, reference_step=8, active_width=32)
    calibration = default_calibration()
    calibration["homing_limit_steps"] = 5

    with pytest.raises(RuntimeError, match="did not release"):
        home_drum(drum, calibration)

    assert drum.released


def test_motion_targets_are_relative_to_configured_reference_character():
    calibration = default_calibration()
    calibration["steps_per_revolution"] = 160
    calibration["reference_character"] = "5"
    calibration["signed_offset_steps"] = 2

    assert target_steps(calibration, "5") == 2
    assert target_steps(calibration, "6") == 149
    assert target_steps(calibration, "4") == 15


def test_calibrated_character_positions_override_nominal_spacing():
    calibration = default_calibration()
    calibration["steps_per_revolution"] = 160
    calibration["character_positions"]["5"] = 37
    calibration["character_positions"]["6"] = 51

    assert target_steps(calibration, "5") == 37
    assert target_steps(calibration, "6") == 51


def test_first_calibrated_character_seeds_all_positions_from_home():
    calibration = default_calibration()
    calibration["steps_per_revolution"] = 160

    seed_character_positions(calibration, "5", 37)

    assert calibration["character_positions"]["5"] == 37
    assert calibration["character_positions"]["6"] == 24
    assert calibration["character_positions"]["4"] == 50


def test_calibration_accepts_arbitrary_character_order():
    calibration = default_calibration()
    calibration["character_order"] = calibration["character_order"][::-1]
    calibration["character_labels"]["pictograph"] = "smiley-face"
    calibration["reverse_direction"] = True

    normalized = validate_calibration({"drum_0": calibration})

    assert normalized["drum_0"]["character_order"] == calibration["character_order"]
    assert normalized["drum_0"]["character_labels"]["pictograph"] == "smiley-face"
    assert normalized["drum_0"]["reverse_direction"] is True


def test_target_lookup_uses_configured_physical_order_when_positions_are_unset():
    calibration = default_calibration()
    calibration["steps_per_revolution"] = 160
    calibration["character_order"] = calibration["character_order"][::-1]

    assert target_steps(calibration, "0") == 133


def test_calibration_requires_all_digits_blank_and_pictograph():
    calibration = default_calibration()
    calibration["character_order"] = [character for character in calibration["character_order"] if character != "7"]
    calibration["character_order"].append("blank")

    with pytest.raises(StorageError, match="each character exactly once"):
        validate_calibration({"drum_0": calibration})


def test_unchanged_target_does_not_request_motion():
    assert reconcile_targets(("0", "0", "7"), ("0", "0", "7")) == {
        "changed": False,
        "home_all": False,
        "target": ("0", "0", "7"),
    }


def test_display_model_is_fixed_black_and_white_with_selected_fonts():
    model = display_model(SCHEDULED, vacation(), "007")
    assert (model["width"], model["height"]) == (DISPLAY_WIDTH, DISPLAY_HEIGHT)
    assert model["palette"] == ("black", "white")
    assert model["primary_font"] == PRIMARY_FONT
    assert model["data_font"] == DATA_FONT


def test_flight_layout_formats_date_route_and_status():
    trip = vacation(
        transportation={"mode": "flight", "origin": "PHL", "destination": "FCO", "flight_number": "AA 718"}
    )
    model = compose_display(SCHEDULED, trip, "007")
    assert model["content"]["date"] == "18 JUN 2027"
    assert model["content"]["transportation"] == {
        "mode": "flight",
        "route": "PHL – FCO",
        "flight_number": "AA 718",
    }
    assert model["content"]["status"] == "DEPARTURE SOON"
    assert compose_display(SCHEDULED, trip, "007", {"time_format": "12h"})["content"]["time"] == "4:30 PM"


def test_custom_and_none_layouts_use_their_approved_regions():
    custom = vacation(transportation={"mode": "custom", "heading": "TRAIN", "text": "Roma Termini"})
    custom_model = compose_display(SCHEDULED, custom, "020")
    assert custom_model["content"]["transportation"] == {
        "mode": "custom",
        "heading": "TRAIN",
        "text": "Roma Termini",
    }
    none_model = compose_display("unplanned")
    assert none_model["content"]["transportation"] == {"mode": "none"}
    assert none_model["content"]["status"] == "TIME TO PLAN"


def test_active_status_override_and_preview_change():
    trip = vacation(status_override="READY TO GO")
    first = compose_display(ACTIVE, trip)
    second = compose_display(ACTIVE, dict(trip, subtitle="Italy"))
    assert first["content"]["status"] == "READY TO GO"
    assert preview_changed(first, second)
    assert not preview_changed(first, first)


def test_preview_change_ignores_mechanical_countdown():
    model = compose_display(SCHEDULED, vacation(), "007")
    changed_countdown = compose_display(SCHEDULED, vacation(), "006")
    assert not preview_changed(model, changed_countdown)


def test_unplanned_state_ignores_status_override():
    trip = vacation(status_override="CUSTOM STATUS")
    assert compose_display("unplanned", trip)["content"]["status"] == "TIME TO PLAN"


def test_display_accepts_natural_text_and_defers_width_to_renderer():
    value = "A destination name longer than twenty characters"
    model = compose_display(SCHEDULED, vacation(destination=value), "007")
    assert model["content"]["destination"] == value


def test_fit_text_chooses_size_then_ellipsis_when_needed():
    measure = lambda text, size: len(text) * size
    assert fit_text("ROME", "destination", measure) == {
        "text": "ROME",
        "size": 72,
        "truncated": False,
    }
    fitted = fit_text("A very long destination name", "destination", measure)
    assert fitted["size"] == 24
    assert fitted["truncated"]
    assert fitted["text"].endswith("…")


def test_application_controller_is_authoritative_for_vacation_and_motion():
    controller = ApplicationController(now("2027-06-17", "16:29"))
    assert controller.snapshot()["target"] == ["blank", "blank", "blank"]
    controller.set_vacation(vacation())
    snapshot = controller.snapshot()
    assert snapshot["state"] == SCHEDULED
    assert snapshot["target"] == ["0", "0", "2"]
    assert snapshot["motion_pending"]
    assert controller.take_motion_request()["target"] == ("0", "0", "2")
    assert not controller.snapshot()["motion_pending"]


def test_home_before_update_setting_keeps_startup_home_but_allows_direct_updates():
    controller = ApplicationController(
        now("2027-06-17", "16:29"),
        vacation(),
        settings={"home_before_update": False},
    )

    assert controller.take_motion_request()["home_all"] is True
    controller.set_vacation(vacation(departure_date="2027-06-20"))

    assert controller.take_motion_request()["home_all"] is False


def test_home_on_startup_can_leave_drums_stationary_until_first_update():
    controller = ApplicationController(
        now("2027-06-17", "16:29"),
        vacation(),
        settings={"home_on_startup": False},
    )

    assert not controller.snapshot()["motion_pending"]
    controller.set_vacation(vacation(departure_date="2027-06-20"))

    assert controller.take_motion_request()["home_all"] is True


def test_explicit_home_action_overrides_direct_update_setting():
    controller = ApplicationController(
        now("2027-06-17", "16:29"),
        vacation(),
        settings={"home_before_update": False},
    )
    controller.take_motion_request()

    controller.request_action("home_all")

    assert controller.take_motion_request()["home_all"] is True


def test_runtime_snapshot_separates_static_display_model():
    controller = ApplicationController(now("2027-06-17", "16:29"), vacation())
    assert "display" not in controller.snapshot()
    assert controller.display_snapshot()["content"]["destination"] == "Rome"


def test_application_controller_commands_are_atomic_and_actions_are_explicit():
    controller = ApplicationController(now("2027-06-17", "16:29"))
    controller.apply_command({"type": "set_vacation", "vacation": vacation()})
    with pytest.raises(ValidationError):
        controller.apply_command({"type": "set_vacation", "vacation": vacation(destination="")})
    assert controller.snapshot()["vacation"]["destination"] == "Rome"
    controller.apply_command({"type": "action", "action": "refresh_display"})
    assert controller.snapshot()["motion_pending"]
    with pytest.raises(ValueError):
        controller.apply_command({"type": "action", "action": "unknown"})


def test_refresh_actions_separate_display_refresh_from_mechanical_home():
    controller = ApplicationController(now("2027-06-17", "16:29"), vacation())
    controller.take_motion_request()

    controller.request_action("refresh_display")
    assert not controller.snapshot()["motion_pending"]
    assert controller.snapshot()["display_refresh_pending"]
    assert controller.take_display_refresh_request()

    controller.request_action("home_and_refresh")
    assert controller.snapshot()["motion_pending"]
    assert controller.snapshot()["display_refresh_pending"]


def test_application_controller_keeps_previous_vacation_when_evaluation_fails():
    controller = ApplicationController(now("2027-06-17", "16:29"))
    controller.set_vacation(vacation())
    controller.take_motion_request()
    before = controller.snapshot()

    with pytest.raises(ValueError, match="outside the supported display range"):
        controller.set_vacation(vacation(departure_date="2030-06-18"))

    assert controller.snapshot() == before


def test_preview_contains_native_svg_dimensions_and_all_scenarios():
    preview = build_preview_html()
    assert preview.count('viewBox="0 0 792 272"') == 5
    assert "Scheduled flight" in preview
    assert "Active vacation" in preview
    assert "Unplanned" in preview
    assert "Barlow Condensed" in preview
    assert "IBM Plex Mono" in preview
    assert "BarlowCondensed-Regular.ttf" in preview
    assert "IBMPlexMono-Regular.ttf" in preview
    assert 'font-size="12"' in preview


def test_single_preview_escapes_content():
    model = compose_display(SCHEDULED, vacation(destination="Rome & Italy"), "007")
    svg = svg_preview(model)
    assert "Rome &amp; Italy" in svg
