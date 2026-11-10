"""Compare the current analysis with a diagnostic omission of the long-bridge rule.

Run alone, with the project's Python. No production code or project is modified.
The second result is diagnostic only: it is not a valid replacement analysis.
"""

import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from oxypanel.geometry import analysis_rules, analyze
from oxypanel.model import Settings
from test_performance_budgets import dense_grid


def main():
    settings = Settings()
    geometry = dense_grid(60, 50, 14.5)
    rules = analysis_rules(settings)
    measurements = []
    cases = [
        ("current", rules),
        ("without_long_bridges_probe_only", {key: value for key, value in rules.items() if key != "long_bridges"}),
    ]
    for name, selected_rules in cases:
        started = time.perf_counter()
        result = analyze(geometry, settings, selected_rules)
        measurements.append({
            "case": name,
            "seconds": round(time.perf_counter() - started, 4),
            "long_bridge_findings": sum(finding["code"] == "LONG_BRIDGE" for finding in result["findings"]),
        })
    print(json.dumps(measurements, indent=2))


if __name__ == "__main__":
    main()
