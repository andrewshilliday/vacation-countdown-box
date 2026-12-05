import sys
from pathlib import Path

import pytest


sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))

from hall_monitor_config import parse_args


def test_defaults_preserve_existing_expander_input():
    assert parse_args([]) == ("mcp23017", 4)


def test_accepts_direct_gpio_pin():
    assert parse_args(["gpio", "8"]) == ("gpio", 8)


def test_accepts_expander_port_b_bit():
    assert parse_args(["mcp23017", "6"]) == ("mcp23017", 6)


@pytest.mark.parametrize(
    "args",
    [
        ["gpio"],
        ["gpio", "8", "extra"],
        ["unknown", "8"],
        ["gpio", "not-a-number"],
        ["gpio", "-1"],
        ["mcp23017", "8"],
    ],
)
def test_rejects_invalid_input_selection(args):
    with pytest.raises(ValueError):
        parse_args(args)
