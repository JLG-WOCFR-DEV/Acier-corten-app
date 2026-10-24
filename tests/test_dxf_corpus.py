"""Reread every shipped motif and the demo with true DXF arcs, within provisional tolerance."""

import json
from pathlib import Path

import pytest
from shapely.errors import GEOSException

from oxypanel.cli import process
from oxypanel.dxf import compare, read_dxf
from oxypanel.motif_catalog import SOURCES
from scripts.update_dxf_corpus import cases, export_panel, panels_for

SNAPSHOT = Path(__file__).parent / "corpus/dxf/entities.json"
CASES = cases()


@pytest.mark.parametrize("entry", [
    pytest.param(entry, marks=pytest.mark.xfail(strict=True, raises=GEOSException, reason=(
        "X1.06: atelier-frondes raw arc reread raises GEOS TopologyException in dxf.compare; "
        "the CLI retries finer arcs. Product code is outside this test-only lot."
    ))) if entry["id"] == "atelier-frondes" else entry for entry in CASES
], ids=lambda entry: entry["id"])
def test_catalogue_and_demo_roundtrip_with_stable_entity_counts(tmp_path, entry):
    expected = json.loads(SNAPSHOT.read_text())["entries"][entry["id"]]
    settings, panels = panels_for(entry)
    assert len(panels) == len(expected) == entry["panels"]
    for index, (panel, counts) in enumerate(zip(panels, expected), 1):
        path = tmp_path / f"panel-{index}.dxf"
        actual = export_panel(path, panel, settings)
        assert actual == counts
        comparison = compare(panel, read_dxf(path, settings.panel_height_mm, settings.tolerance_mm), settings.tolerance_mm)
        assert comparison["passed"], comparison
        assert comparison["boundary_deviation_mm"] <= settings.tolerance_mm


def test_entity_snapshot_covers_all_catalogue_entries_and_the_demo():
    value = json.loads(SNAPSHOT.read_text())
    assert value["purpose"] == "provisional_review_only"
    assert set(value["entries"]) == {entry["id"] for entry in CASES}
    assert any(p["CIRCLE"] > 0 for panels in value["entries"].values() for p in panels)
    assert any(p["arc_segments"] > 0 for panels in value["entries"].values() for p in panels)


def test_frondes_production_export_retries_after_the_raw_arc_failure(tmp_path):
    entry = next(entry for entry in CASES if entry["id"] == "atelier-frondes")
    settings, _ = panels_for(entry)
    report = process(SOURCES / entry["source"], tmp_path / "output", settings)
    assert report["panels"][0]["dxf_roundtrip"]["passed"]
