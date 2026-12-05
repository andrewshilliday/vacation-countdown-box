"""Argument parsing shared by the Hall monitor and desktop tests."""

DEFAULT_SOURCE = "mcp23017"
DEFAULT_INPUT = 4


def parse_args(args):
    """Return ``(source, input_number)`` from positional monitor arguments."""
    if not args:
        return DEFAULT_SOURCE, DEFAULT_INPUT
    if len(args) != 2:
        raise ValueError("usage: hall_monitor.py [mcp23017|gpio] <bit-or-pin>")

    source = args[0].lower()
    if source not in ("mcp23017", "gpio"):
        raise ValueError("source must be 'mcp23017' or 'gpio'")

    try:
        input_number = int(args[1])
    except ValueError:
        raise ValueError("bit-or-pin must be an integer")

    if input_number < 0:
        raise ValueError("bit-or-pin must not be negative")
    if source == "mcp23017" and input_number > 7:
        raise ValueError("MCP23017 port-B bit must be between 0 and 7")

    return source, input_number
