"""Wind regression under provisional defaults; never a manufacturing qualification."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.update_catalog_wind_snapshot import entries, summarize, wind_cases

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests/snapshots/catalog_wind.json"
ENTRIES = entries()


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda entry: entry["id"])
def test_catalogue_passed_controls_keep_wind_yield_below_one_under_provisional_defaults(entry):
    expected = json.loads(SNAPSHOT.read_text())["entries"][entry["id"]]
    metrics = wind_cases(entry)
    assert len(metrics) == len(expected) == entry["panels"]
    for actual, baseline in zip(metrics, expected):
        ratio = actual["supports"][actual["governing_support"]]["yield_ratio"]
        assert ratio is not None and ratio < 1, f"{entry['id']}: provisional wind ratio {ratio}"
        assert actual["design_pressure_kN_m2"] == pytest.approx(
            actual["wind_pressure_kN_m2"] * actual["pressure_coefficient"] * actual["load_factor"])
        assert actual["yield_source"] == "provisional_default"
        assert "provisoire" in actual["yield_source_text"]
        assert summarize(actual) == baseline


def test_wind_snapshot_tracks_exactly_the_eligible_catalogue_entries():
    value = json.loads(SNAPSHOT.read_text())
    assert value["status"] == "provisional_not_confirmed_by_oxymax"
    assert set(value["entries"]) == {entry["id"] for entry in ENTRIES}
    assert {"atelier-bambou", "atelier-ramures", "atelier-cellules", "atelier-canopee",
            "atelier-feuilles", "atelier-treillis"} <= set(value["entries"])


@pytest.mark.parametrize("script,baseline", [
    ("update_catalog_wind_snapshot.py", "tests/snapshots/catalog_wind.json"),
    ("update_dxf_corpus.py", "tests/corpus/dxf/entities.json"),
])
def test_regeneration_requires_explicit_update_flag(script, baseline):
    path = ROOT / baseline
    before = path.read_bytes()
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / script)], capture_output=True, text=True)
    assert result.returncode == 2 and "--update is required" in result.stderr
    assert path.read_bytes() == before
