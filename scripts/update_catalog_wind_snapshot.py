"""Regenerate the provisional catalogue wind snapshot only with explicit --update.

This records the existing model and its provisional defaults, not Oxymax approval.
"""

import argparse
import json
from pathlib import Path

from oxypanel.flatness import flatness
from oxypanel.geometry import split_panels
from oxypanel.motif_catalog import SOURCES, entry_site, read_catalog
from oxypanel.model import Settings
from oxypanel.svg import read_svg

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests/snapshots/catalog_wind.json"


def entries():
    # The atelier collection keeps its wind cases when OPEN_AREA moves a motif to review.
    return [entry for entry in read_catalog()["entries"]
            if entry.get("reference") or entry["expectedGeometry"] == "checked_in_supported_scope"]


def wind_cases(entry):
    ref = entry.get("reference") or {}
    settings = Settings(panel_width_mm=entry["panelWidthMm"], panel_height_mm=entry["panelHeightMm"],
                        panels=entry["panels"], gap_mm=ref.get("gapMm", 30),
                        thickness_mm=ref.get("thicknessMm", 3), density_kg_m3=ref.get("densityKgM3", 7850))
    geometry = read_svg(SOURCES / entry["source"], settings.width_mm, settings.panel_height_mm, settings.tolerance_mm)
    return [flatness(panel, settings, site=entry_site(entry))[0] for panel in split_panels(geometry, settings)]


def summarize(metrics):
    return {
        "solidity": round(metrics["solidity"], 4),
        "pressure_coefficient": round(metrics["pressure_coefficient"], 4),
        "rule": metrics["pressure_coefficient_rule"],
        "governing_support": metrics["governing_support"],
        "yield_ratio": round(metrics["supports"][metrics["governing_support"]]["yield_ratio"], 2),
    }


def snapshot():
    return {"schema_version": 1, "status": "provisional_not_confirmed_by_oxymax",
            "entries": {entry["id"]: [summarize(metrics) for metrics in wind_cases(entry)] for entry in entries()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="Explicitly replace the versioned provisional snapshot")
    args = parser.parse_args()
    if not args.update:
        parser.error("--update is required to regenerate the snapshot")
    value = snapshot()
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    print(f"Updated {len(value['entries'])} provisional wind cases in {SNAPSHOT.relative_to(ROOT)}")
