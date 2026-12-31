from pathlib import Path
import pytest
from oxypanel import projects, corrections
from oxypanel.mechanical_case import digest
from oxypanel.model import InputError


def project(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path fill-rule="evenodd" d="M0 0H100V200H0Z M40 50H60V150H40Z"/></svg>'
    )
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    return root


def test_proposal_is_not_applied_then_undo_redo(tmp_path):
    root = project(tmp_path)
    original = projects.snapshot(root)["project"]["source"]["sha256"]
    proposal = corrections.propose(root, 1, "bridge", {"start": [35, 100], "end": [65, 100], "width_mm": 8})
    assert proposal["added_metal_mm2"] == pytest.approx(160)
    assert projects.snapshot(root)["project"]["source"]["sha256"] == original
    applied = corrections.apply(root, proposal["id"])
    assert applied["panels"][0]["metrics"]["holes"] == 2
    assert len(applied["project"]["revisions"]) == 2
    with pytest.raises(InputError, match="obsolète"):
        corrections.apply(root, proposal["id"])
    undone = corrections.history(root, -1)
    assert undone["project"]["source"]["sha256"] == original
    assert undone["panels"][0]["metrics"]["holes"] == 1
    redone = corrections.history(root, 1)
    assert redone["panels"][0]["metrics"]["holes"] == 2


def test_preview_does_not_persist_a_proposal(tmp_path):
    root = project(tmp_path)
    first = corrections.preview(root, 1, "bridge", {"start": [35, 100], "end": [65, 100], "width_mm": 8})
    second = corrections.preview(root, 1, "bridge", {"start": [35, 100], "end": [65, 100], "width_mm": 8})
    assert first["persisted"] is False and first["purpose"].startswith("transient")
    assert first["added_metal_mm2"] == pytest.approx(160)
    assert "<svg" in first["preview_svg"]
    assert not (root / "proposals").exists()
    assert second["preview_svg"] == first["preview_svg"]
    with pytest.raises(InputError):
        corrections.preview(root, 1, "bridge", {"start": [-5, 0], "end": [10, 0], "width_mm": 4})


def _panel_wkt(snapshot, index):
    revision = next(
        item for item in snapshot["project"]["revisions"] if item["id"] == snapshot["project"]["active_revision"]
    )
    return (Path(snapshot["path"]) / revision["directory"] / f"panel-{index:02d}.wkt").read_text()


def test_three_panels_change_only_the_targeted_piece_and_undo_restores_it(tmp_path):
    source = tmp_path / "triptych.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 80"><path fill-rule="evenodd" d="M0 0H100V80H0Z M40 20H60V50H40Z M120 0H220V80H120Z M160 20H180V50H160Z M240 0H340V80H240Z M280 20H300V50H280Z"/></svg>'
    )
    root = tmp_path / "project"
    projects.new_project(
        root, source, {"panel_width_mm": 100, "panel_height_mm": 80, "panels": 3, "gap_mm": 20, "thickness_mm": 3}
    )
    before = projects.analyze_project(root)
    assert [panel["metrics"]["holes"] for panel in before["panels"]] == [1, 1, 1]
    assert all(panel["dxf_roundtrip"]["passed"] for panel in before["panels"])
    areas = [panel["metrics"]["metal_area_mm2"] for panel in before["panels"]]
    originals = [_panel_wkt(before, index) for index in (1, 2, 3)]
    source_hash = before["project"]["source"]["sha256"]
    thickness = before["project"]["settings"]["thickness_mm"]
    revision = before["project"]["active_revision"]
    configuration = digest({"settings": before["project"]["settings"], "mechanical": before["project"]["mechanical"]})
    before["project"]["history"].append(
        {
            "id": "calculation-old",
            "directory": "calculations/calculation-old",
            "revision": revision,
            "panel": 2,
            "solver": "aster",
            "study": False,
            "created_utc": "2026-09-22T00:00:00+00:00",
            "configuration_sha256": configuration,
            "execution_status": "completed",
        }
    )
    projects.save(root, before["project"])
    proposal = corrections.propose(root, 2, "remove_hole", {"center": [50, 35]})
    assert proposal["before"]["metrics"]["metal_area_mm2"] == pytest.approx(areas[1])
    assert proposal["after"]["metrics"]["metal_area_mm2"] > areas[1]
    assert proposal["after"]["metrics"]["holes"] == 0
    applied = corrections.apply(root, proposal["id"])
    assert applied["project"]["settings"]["thickness_mm"] == thickness
    assert [panel["metrics"]["holes"] for panel in applied["panels"]] == [1, 0, 1]
    assert applied["panels"][1]["metrics"]["metal_area_mm2"] == pytest.approx(
        proposal["after"]["metrics"]["metal_area_mm2"]
    )
    assert applied["panels"][1]["dxf_roundtrip"]["passed"]
    assert _panel_wkt(applied, 1) == originals[0]
    assert _panel_wkt(applied, 3) == originals[2]
    assert _panel_wkt(applied, 2) != originals[1]
    assert applied["runs"][0]["current"] is False
    restored = corrections.history(root, -1)
    assert restored["project"]["source"]["sha256"] == source_hash
    assert [panel["metrics"]["holes"] for panel in restored["panels"]] == [1, 1, 1]
    assert [_panel_wkt(restored, index) for index in (1, 2, 3)] == originals


def test_corpus_hole_removal_keeps_dxf_and_thickness(tmp_path):
    root = tmp_path / "holes"
    projects.new_project(
        root, Path("examples/02-round-holes.svg"), {"panel_width_mm": 900, "panel_height_mm": 1800, "thickness_mm": 3}
    )
    analyzed = projects.analyze_project(root)
    holes = analyzed["panels"][0]["metrics"]["holes"]
    area = analyzed["panels"][0]["metrics"]["metal_area_mm2"]
    assert holes > 1 and analyzed["panels"][0]["dxf_roundtrip"]["passed"]
    proposal = corrections.propose(root, 1, "remove_hole", {"center": [180, 250]})
    applied = corrections.apply(root, proposal["id"])
    assert applied["panels"][0]["metrics"]["holes"] == holes - 1
    assert applied["panels"][0]["metrics"]["metal_area_mm2"] > area
    assert applied["panels"][0]["dxf_roundtrip"]["passed"]
    assert applied["project"]["settings"]["thickness_mm"] == 3
    slots = tmp_path / "slots"
    projects.new_project(
        slots, Path("examples/06-long-slots.svg"), {"panel_width_mm": 900, "panel_height_mm": 1800, "thickness_mm": 3}
    )
    slotted = projects.analyze_project(slots)
    assert slotted["panels"][0]["metrics"]["holes"] > 1
    slot_area = slotted["panels"][0]["metrics"]["metal_area_mm2"]
    closed = corrections.apply(slots, corrections.propose(slots, 1, "remove_hole", {"center": [55, 900]})["id"])
    assert closed["panels"][0]["metrics"]["holes"] == slotted["panels"][0]["metrics"]["holes"] - 1
    assert closed["panels"][0]["metrics"]["metal_area_mm2"] > slot_area
    assert closed["panels"][0]["dxf_roundtrip"]["passed"]
    assert closed["project"]["settings"]["thickness_mm"] == 3


def test_measured_session_restores_the_same_motif(tmp_path):
    import time

    started = time.perf_counter()
    root = project(tmp_path)
    before = _panel_wkt(projects.snapshot(root), 1)
    errors = []
    try:
        preview = corrections.preview(root, 1, "bridge", {"start": [35, 100], "end": [65, 100], "width_mm": 8})
        assert preview["persisted"] is False
        proposal = corrections.propose(root, 1, "bridge", {"start": [35, 100], "end": [65, 100], "width_mm": 8})
        applied = corrections.apply(root, proposal["id"])
        assert applied["panels"][0]["dxf_roundtrip"]["passed"]
        assert applied["panels"][0]["metrics"]["holes"] == 2
        restored = corrections.history(root, -1)
    except Exception as exc:
        errors.append(str(exc))
        restored = None
    elapsed = time.perf_counter() - started
    assert errors == []
    assert _panel_wkt(restored, 1) == before
    assert elapsed < 30
    print(f"MEASURED session_seconds={elapsed:.4f} errors={len(errors)}")


def test_hole_removal_and_thickening_are_bounded(tmp_path):
    root = project(tmp_path)
    hole = corrections.propose(root, 1, "remove_hole", {"center": [50, 80]})
    assert hole["after"]["metrics"]["holes"] == 0
    assert hole["added_metal_mm2"] == pytest.approx(2000)
    local = corrections.propose(root, 1, "thicken", {"center": [40, 80], "radius_mm": 20, "amount_mm": 3})
    assert 0 < local["added_metal_mm2"] < 2000
    with pytest.raises(InputError):
        corrections.propose(root, 1, "thicken", {"center": [1000, 80], "radius_mm": 20, "amount_mm": 3})
    with pytest.raises(InputError):
        corrections.propose(root, 1, "remove_hole", {"center": [0, 0]})


def test_contour_simplification_proposal_preserves_original_and_restores_exactly(tmp_path):
    root = tmp_path / "ramures"
    projects.new_project(
        root, Path("examples/atelier-ramures.svg"), {"panel_width_mm": 900, "panel_height_mm": 1800, "thickness_mm": 3}
    )
    initial = projects.analyze_project(root)
    before = _panel_wkt(initial, 1)
    source_hash = initial["project"]["source"]["sha256"]
    proposal = corrections.propose(root, 1, "simplify_contours", {"tolerance_mm": 0.05})
    assert proposal["purpose"] == "proposal_only_not_applied"
    assert projects.snapshot(root)["project"]["source"]["sha256"] == source_hash
    assert _panel_wkt(projects.snapshot(root), 1) == before
    metrics = proposal["change_metrics"]
    assert metrics["vertices_after"] < metrics["vertices_before"]
    assert metrics["boundary_deviation_mm"] <= 0.05 + 1e-9 and metrics["difference_fraction_of_metal"] <= 0.001
    applied = corrections.apply(root, proposal["id"])
    assert applied["panels"][0]["dxf_roundtrip"]["passed"]
    assert applied["panels"][0]["metrics"]["holes"] == initial["panels"][0]["metrics"]["holes"]
    assert applied["project"]["settings"]["thickness_mm"] == 3
    assert _panel_wkt(applied, 1) != before
    restored = corrections.history(root, -1)
    assert _panel_wkt(restored, 1) == before and restored["project"]["source"]["sha256"] == source_hash


@pytest.mark.parametrize("tolerance", [None, True, 0, -1, float("nan"), 0.151, 2])
def test_simplification_rejects_unbounded_parameters(tmp_path, tolerance):
    from shapely.geometry import box
    from oxypanel.model import Settings

    with pytest.raises(InputError):
        corrections.transform_panel(
            box(0, 0, 100, 200),
            Settings(panel_width_mm=100, panel_height_mm=200),
            "simplify_contours",
            {"tolerance_mm": tolerance},
        )


def test_simplification_refuses_noop():
    from shapely.geometry import box
    from oxypanel.model import Settings

    with pytest.raises(InputError, match="ne change pas"):
        corrections.transform_panel(
            box(0, 0, 100, 200),
            Settings(panel_width_mm=100, panel_height_mm=200),
            "simplify_contours",
            {"tolerance_mm": 0.05},
        )


def test_simplification_refuses_excessive_area_change_or_outer_dimensions():
    from shapely.geometry import Point, Polygon
    from oxypanel.model import Settings

    settings = Settings(panel_width_mm=100, panel_height_mm=200)
    with pytest.raises(InputError, match="0,1 %"):
        corrections.transform_panel(
            Point(50, 100).buffer(2, quad_segs=32), settings, "simplify_contours", {"tolerance_mm": 0.05}
        )
    outline = Polygon([(0, 0), (100, 0), (100, 200), (50, 200.01), (0, 200), (0, 0)])
    with pytest.raises(InputError, match="dimensions"):
        corrections.transform_panel(outline, settings, "simplify_contours", {"tolerance_mm": 0.05})
