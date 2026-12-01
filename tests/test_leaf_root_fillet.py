from pathlib import Path
import math
import runpy

import numpy as np
import pytest
from shapely import LineString, box

from oxypanel.svg import read_svg

pilot = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/study_leaf_root.py"))


def test_tangent_fillets_preserve_the_neck_and_leaf():
    original = pilot["pilot_geometry"](False)
    rounded = pilot["pilot_geometry"](True)
    assert rounded.is_valid and rounded.covers(original)
    added = rounded.difference(original)
    assert len(added.geoms) == 2 and box(20, 198, 21, 202).covers(added)
    assert rounded.intersection(LineString([(22, 198), (22, 202)])).length == pytest.approx(2)
    ideal_area = 2 * (1 - math.pi / 4)
    assert ideal_area < added.area < ideal_area + 0.005
    for patch, cy in zip(sorted(added.geoms, key=lambda p: p.centroid.y), [198, 202], strict=True):
        boundary = list(patch.exterior.coords)[:-1]
        on_arc = [(x, y) for x, y in boundary if math.isclose(math.hypot(x - 21, y - cy), 1, abs_tol=1e-10)]
        assert len(on_arc) == 13
        assert (20, cy) in on_arc and (21, 199 if cy == 198 else 201) in on_arc


def test_exported_pilot_matches_the_solver_geometry():
    geometry = pilot["pilot_geometry"](True)
    path = pilot["PILOT"].with_name("feuille-fin-r1.svg")
    assert read_svg(path, 400, 400).symmetric_difference(geometry).area < 1e-8


def test_extra_refinement_requires_the_rounded_geometry(tmp_path):
    destination = tmp_path / "study"
    with pytest.raises(pilot["InputError"], match="congé"):
        pilot["study"](None, destination, refine_fillet=True)
    assert not destination.exists()


def test_extra_refinement_requires_the_fifth_mesh_for_a_verdict():
    passed = {"loaded": {"passed": True}, "unloaded": {"passed": True}}
    row = {"checks": passed, "root_checks": passed}
    summary = {
        "levels": [{}, row, row, row],
        "radii_mm": [5, 4, 3, math.sqrt(8)],
        "convergence": "not_evaluated",
        "root_convergence": "not_evaluated",
    }
    pilot["finish"](summary)
    assert summary["convergence"] == summary["root_convergence"] == "not_evaluated"
    summary["levels"].append({"checks": passed, "root_checks": {**passed, "loaded": {"passed": False}}})
    pilot["finish"](summary)
    assert summary["convergence"] == "converged"
    assert summary["root_convergence"] == "not_converged"


@pytest.mark.parametrize("segments", [24, 48])
def test_refined_arc_changes_only_the_two_fillets(segments):
    coarse = pilot["pilot_geometry"](True)
    fine = pilot["pilot_geometry"](True, segments)
    assert fine.is_valid
    assert coarse.covers(fine)
    removed = coarse.difference(fine)
    assert box(20, 198, 21, 202).covers(removed)
    nominal = pilot["pilot_geometry"](False)
    # Area between the two corners and two inscribed quarter circles.
    assert fine.area - nominal.area == pytest.approx(2 - segments * math.sin(math.pi / (2 * segments)))


def test_arc_reshaping_keeps_interior_nodes_and_places_chord_midpoints(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    reshape = runpy.run_path(str(folder / "study_leaf_arc.py"))["reshape_nodes"]
    angle = math.pi / 24
    # A quarter of the way along the first of twelve chords.
    start = (20, 198)
    end = (21 - math.cos(angle), 198 + math.sin(angle))
    point = [(3 * a + b) / 4 for a, b in zip(start, end, strict=True)]
    coords = {"1": [*point, 0], "2": [20.1, 200, 0]}
    for segments in (24, 48):
        actual = reshape(coords, segments)
        frac = segments / 48
        step = math.pi / (2 * segments)
        assert actual[1] == pytest.approx([20 + frac * (1 - math.cos(step)), 198 + frac * math.sin(step), 0])
        assert actual[2] == coords["2"]
    assert coords["1"] == [*point, 0]


def test_joint_convergence_rejects_cancelling_errors(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    passes = runpy.run_path(str(folder / "compare_leaf_joint.py"))["joint_passes"]
    checks = {
        f"{prior}/L4-48": {phase: {"passed": True} for phase in ("loaded", "unloaded")}
        for prior in ("L3-24", "L4-24", "L3-48")
    }
    assert passes(checks)
    checks["L3-48/L4-48"]["loaded"]["passed"] = False
    assert not passes(checks)


@pytest.mark.parametrize("radius", [0.75, 1.25])
def test_radius_preserves_neck_width_and_scales_added_metal(radius, monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    adjust = runpy.run_path(str(folder / "study_leaf_arc.py"))["adjust_radius"]
    nodes = {1: [21.0, 199.0, 0.0], 2: [20.0, 202.0, 0.0], 3: [50.0, 199.0, 0.0]}
    adjust(nodes, radius)
    assert nodes == {1: [20 + radius, 199.0, 0.0], 2: [20.0, 201 + radius, 0.0], 3: [50.0, 199.0, 0.0]}
    base = pilot["pilot_geometry"](False).area
    nominal = pilot["pilot_geometry"](True, 48).area
    shaped = pilot["pilot_geometry"](True, 48, radius)
    assert shaped.area - base == pytest.approx((nominal - base) * radius**2)
    assert shaped.intersection(LineString([(22, 198), (22, 202)])).length == pytest.approx(2)


@pytest.mark.parametrize("width", [1.75, 2.25, 2.5, 3.0, 3.5])
def test_width_adjustment_translates_fillets_without_changing_radius(width, monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    shift = runpy.run_path(str(folder / "study_leaf_arc.py"))["shift_neck_width"]
    upper_arc = [(21 - math.cos(i * math.pi / 96), 202 - math.sin(i * math.pi / 96)) for i in range(49)]
    points = np.array([*upper_arc, (25, 199), (25, 201), (0, 199), (130, 201)])
    adjusted = shift(points, width)
    radius = np.linalg.norm(adjusted[:49] - [21, 201 + width / 2], axis=1)
    assert radius == pytest.approx(np.ones(49))
    assert adjusted[49:51, 1] == pytest.approx([200 - width / 2, 200 + width / 2])
    np.testing.assert_array_equal(adjusted[51:], points[51:])


def test_combined_effect_uses_the_two_isolated_changes(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    estimate = runpy.run_path(str(folder / "compare_leaf_width_radius.py"))["additive_peak"]
    peaks = {(2.0, 1.0): 300, (1.75, 1.0): 380, (2.0, 0.75): 320, (1.75, 0.75): 410}
    predicted = estimate(peaks, 1.75, 0.75)
    assert predicted == 400
    assert peaks[1.75, 0.75] - predicted == 10
    assert estimate(peaks, 1.75, 1.0) == 380
    assert estimate(peaks, 2.0, 0.75) == 320
