"""Reread every shipped motif and the demo with true DXF arcs, within provisional tolerance."""

import json
from pathlib import Path

import pytest

from oxypanel.cli import process
from oxypanel.dxf import compare, read_dxf
from oxypanel.motif_catalog import SOURCES
from scripts.update_dxf_corpus import cases, export_panel, panels_for

SNAPSHOT = Path(__file__).parent / "corpus/dxf/entities.json"
CASES = cases()


# One raw arc of these panels crosses a nearby contour on reread: the comparison refuses that file,
# without a GEOS exception, and the CLI writes finer arcs instead (last test).
RAW_ARCS_REFUSED = {"atelier-frondes": [1], "atelier-canopee-lattes": [1]}

# arc_segments is a compression statistic, not a conformance result, and it is chaotic in the last
# bits of the input: _bulged starts each ring on its sharpest corner, and most rings tie there
# (every ring of Frondes), so a 1e-12 mm change of the coordinates moves the start vertex and the
# greedy arc runs after it. Moving every vertex by at most 1e-12 mm spreads the corpus over 0.58x to
# 1.26x of the snapshot (Frondes 220 to 400 around 350); macOS arm64 and Python 3.13 on Linux land
# in that spread. CIRCLE and LWPOLYLINE counts did not move and stay exact; arc counts must keep
# their sign and stay within a factor of 2, which still catches arc fitting switching off or
# collapsing. The round trip below stays exact: every exported file is reread within tolerance.
ARC_FACTOR = 2


def same_counts(actual, expected):
    assert {key: actual[key] for key in ("CIRCLE", "LWPOLYLINE")} == {key: expected[key] for key in ("CIRCLE", "LWPOLYLINE")}
    arcs, frozen = actual["arc_segments"], expected["arc_segments"]
    assert (arcs > 0) == (frozen > 0) and frozen / ARC_FACTOR <= arcs <= frozen * ARC_FACTOR, (arcs, frozen)


@pytest.mark.parametrize("entry", CASES, ids=lambda entry: entry["id"])
def test_catalogue_and_demo_roundtrip_with_stable_entity_counts(tmp_path, entry):
    expected = json.loads(SNAPSHOT.read_text())["entries"][entry["id"]]
    settings, panels = panels_for(entry)
    assert len(panels) == len(expected) == entry["panels"]
    for index, (panel, counts) in enumerate(zip(panels, expected), 1):
        path = tmp_path / f"panel-{index}.dxf"
        same_counts(export_panel(path, panel, settings), counts)
        comparison = compare(panel, read_dxf(path, settings.panel_height_mm, settings.tolerance_mm), settings.tolerance_mm)
        if index in RAW_ARCS_REFUSED.get(entry["id"], []):
            assert not comparison["passed"], comparison
            continue
        assert comparison["passed"], comparison
        assert comparison["boundary_deviation_mm"] <= settings.tolerance_mm


def test_entity_snapshot_covers_all_catalogue_entries_and_the_demo():
    value = json.loads(SNAPSHOT.read_text())
    assert value["purpose"] == "provisional_review_only"
    assert set(value["entries"]) == {entry["id"] for entry in CASES}
    assert any(p["CIRCLE"] > 0 for panels in value["entries"].values() for p in panels)
    assert any(p["arc_segments"] > 0 for panels in value["entries"].values() for p in panels)


@pytest.mark.parametrize("identifier", RAW_ARCS_REFUSED)
def test_production_export_retries_after_the_raw_arc_failure(tmp_path, identifier):
    entry = next(entry for entry in CASES if entry["id"] == identifier)
    settings, _ = panels_for(entry)
    report = process(SOURCES / entry["source"], tmp_path / "output", settings)
    assert len(report["panels"]) == entry["panels"]
    assert all(panel["dxf_roundtrip"]["passed"] for panel in report["panels"])
