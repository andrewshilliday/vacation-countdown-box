# Vacation Countdown

A standalone Wi-Fi vacation countdown appliance inspired by Solari airport departure boards. Three mechanical split-flap drums display the remaining days; a 792 × 272 E Ink display presents the next trip in the Classic Departures style. The software name is Vacation Countdown; the display header remains NEXT DEPARTURE.

## Start here

- [Requirements](docs/requirements.md): consolidated product baseline.
- [Architecture](docs/architecture.md): proposed software design and unresolved decisions.
- [Hardware](docs/hardware.md): inventory, provisional wiring, verification gates.
- [Display design](docs/display-design.md): approved template and example SVGs.
- [Development plan](docs/development-plan.md): phased work and acceptance gates.
- [AGENTS.md](AGENTS.md): standing instructions for Codex.

## Development on macOS

Open `/Users/andrew/Documents/Projects/vacation-countdown` in VS Code. If a virtual environment already exists, reuse it.

```sh
cd /Users/andrew/Documents/Projects/vacation-countdown
# Only create the environment if it does not exist:
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Choose `.venv/bin/python` in VS Code (Python: Select Interpreter). The tasks `Run starter checks` and `List ESP serial ports` are available from Terminal → Run Task. Listing ports does not flash or actuate the device. No hardware deployment task is provided yet.

For one-click simulator use, open Run and Debug (`⇧⌘D` on macOS), choose `Run simulator dashboard`, and press the green play button. VS Code will start the local server and open the dashboard in a browser. Choose `Generate display preview` to regenerate the static SVG preview. The equivalent commands and simulator URLs are in [simulator/README.md](simulator/README.md).

If Git is not initialized, run `git init`. Review `git status` before committing. This archive deliberately contains neither `.git` nor `.venv`; it can be extracted into an existing checkout without replacing those directories. Review any existing same-named files before extracting.

## First Codex prompt

> Read AGENTS.md and every document under docs/. Review the agreed requirements, proposed architecture, hardware and development plan. Identify inconsistencies, technical concerns and unresolved choices, especially CrowPanel pin availability, the E Ink driver, motor positioning and time handling. Do not begin implementation or deploy anything yet. Let's agree on the first development phase.

## Repository status

The repository contains the portable application rules, desktop simulator,
mobile-oriented settings UI, E Ink display boundary, Wi-Fi/MQTT adapters and
desktop tests. Physical CrowPanel, E Ink panel-driver, motor, Hall-sensor and
pin assignments remain hardware bring-up work. Simulator runtime state and
uploaded credentials/artwork are intentionally excluded by `.gitignore`.
