"""Read-only probes for the 28 October handoff. Run with the project's Python.

The workshop profile is the existing fictitious test fixture, never real Oxymax data.
No project, profile, source or snapshot is written. JSON is printed to stdout.
"""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from shapely.geometry import box
from oxypanel.flatness import flatness
from oxypanel.geometry import analysis_rules, analyze
from oxypanel.model import Settings
from oxypanel.site_conditions import default_site, validate
from test_workshop_v4 import complete_v4


def main():
    settings = Settings()
    plate = box(0, 0, 900, 1800)
    rules = analysis_rules(settings, workshop=complete_v4())
    observations = []
    shapes = {
        "solid_with_provisional_rules": plate,
        "open_56_percent_with_confirmed_density": plate.difference(box(100, 100, 800, 1400)),
        "long_bridge_10_by_300_mm": plate.difference(box(300, 600, 340, 900)).difference(
            box(350, 600, 390, 900)
        ),
    }
    for name, geometry in shapes.items():
        analysis = analyze(geometry, settings, rules)
        observations.append({
            "case": name,
            "long_bridge_rule": rules["long_bridges"],
            "verdict_rows": [
                row for row in analysis["verdict"]["criteria"]
                if row["criterion"] in ("cutting", "flatness")
            ],
            "relevant_findings": [
                finding for finding in analysis["findings"]
                if finding["code"] in ("OPEN_AREA", "LONG_BRIDGE")
            ],
        })

    planted = {**default_site(), "supports": "ground_stakes", "embedment_mm": 1000}
    small = Settings(panel_width_mm=500, panel_height_mm=500, thickness_mm=3)
    metrics, findings = flatness(box(0, 0, 500, 500), small, site=planted)
    observations.append({
        "case": "embedment_greater_than_panel_height",
        "accepted_site": validate(planted),
        "panel_height_mm": 500,
        "ground": metrics["supports"]["ground"],
        "relevant_findings": [finding for finding in findings if finding["code"] == "WIND_YIELD"],
    })
    print(json.dumps(observations, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
