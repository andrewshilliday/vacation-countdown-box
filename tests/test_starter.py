"""Scaffold smoke tests only, not product acceptance tests."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def test_required_documents():
    names = ["requirements", "architecture", "hardware", "display-design", "development-plan"]
    assert (ROOT / "AGENTS.md").is_file()
    assert all((ROOT / "docs" / (name + ".md")).stat().st_size > 0 for name in names)


def test_display_assets():
    for mode in ("flight", "custom", "none", "active", "unplanned"):
        svg = ET.parse(ROOT / "docs" / "assets" / ("classic-" + mode + ".svg")).getroot()
        assert svg.attrib["viewBox"] == "0 0 792 272"
        assert svg.attrib["width"] == "792"
        assert svg.attrib["height"] == "272"
        assert "NEXT DEPARTURE" in " ".join(svg.itertext())


def test_vscode_configuration():
    for filename in ("settings.json", "tasks.json"):
        json.loads((ROOT / ".vscode" / filename).read_text())
