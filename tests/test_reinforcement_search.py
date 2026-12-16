"""Automated reinforcement search: steps, filters, greedy search and project proposal."""

import numpy as np
import pytest
import shapely
from shapely import wkt
from shapely.geometry import Point, Polygon, box

from oxypanel import corrections, projects, reinforcement_search as rs
from oxypanel.model import InputError, Settings
from oxypanel.mechanical_case import read_json

SETTINGS = Settings(panel_width_mm=200, panel_height_mm=300, thickness_mm=3, ligament_alert_mm=10, hole_alert_mm=3)
TIP = (100.0, 200.0)


def _tongue():
    """A frame with one U-shaped opening around a tongue hanging from the top rail."""
    opening = Polygon([(30, 30), (80, 30), (80, 200), (120, 200), (120, 30), (170, 30), (170, 270), (30, 270)])
    return box(0, 0, 200, 300).difference(opening)


def _svg(path):
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
        '<path fill-rule="evenodd" d="M0 0H200V300H0Z M30 30H80V200H120V30H170V270H30Z"/></svg>',
        encoding="utf8",
    )


def _fake_factory(calls=None, original=None):
    """Peak falls as metal is added near the tongue tip; field peaks at the tip."""

    def factory(case, work, solver):
        def solve(geometry, mesh_mm, label):
            if calls is not None:
                calls.append((label, mesh_mm))
            xs = np.arange(1.0, 200.0, mesh_mm)
            ys = np.arange(1.0, 300.0, mesh_mm)
            grid = np.array(np.meshgrid(xs, ys)).reshape(2, -1).T
            nodes = grid[shapely.contains_xy(geometry, grid[:, 0], grid[:, 1])]
            base = original if original is not None else _tongue()
            near = geometry.difference(base).intersection(Point(TIP).buffer(70)).area
            scale = 0.4 / (1 + near / 300.0)
            distance = np.hypot(nodes[:, 0] - TIP[0], nodes[:, 1] - TIP[1])
            uz = -scale * np.exp(-((distance / 80.0) ** 2))
            return {
                "max_displacement_mm": float(np.abs(uz).max()),
                "nodes": nodes,
                "uz": uz,
                "summary": {"label": label, "mesh_mm": mesh_mm},
            }

        return solve

    return factory


def _analyze(_geometry):
    return {"findings": []}


def test_validate_steps_rejects_unknown_fields_and_kinds():
    good = {"kind": "bridge", "points": [[100, 200], [100, 260]], "width_mm": 12, "fillet_radius_mm": 5}
    assert rs.validate_steps([good], SETTINGS)[0]["points"] == [[100, 200], [100, 260]]
    with pytest.raises(InputError, match="champs"):
        rs.validate_steps([{**good, "extra": 1}], SETTINGS)
    with pytest.raises(InputError, match="inconnu"):
        rs.validate_steps([{"kind": "erase"}], SETTINGS)
    with pytest.raises(InputError):
        rs.validate_steps([], SETTINGS)
    with pytest.raises(InputError):
        rs.validate_steps([{**good, "points": [[100, 200], [100, 999]]}], SETTINGS)


def test_bridge_adds_metal_with_fillets_and_keeps_everything_else():
    original = _tongue()
    step = {"kind": "bridge", "points": [[100, 200], [100, 270]], "width_mm": 12.0, "fillet_radius_mm": 5.0}
    changed = rs.apply_steps(original, [step], SETTINGS)
    assert rs.check_change(original, changed, SETTINGS) is None
    added = changed.difference(original)
    # The plain strip is 12 x 70 mm; fillets add a little at both ends, nothing elsewhere.
    assert 840 < added.area < 1000
    assert added.within(Point(100, 235).buffer(60))
    assert original.difference(changed).area <= rs.REMOVED_TOLERANCE_MM2
    # The opening is split in two large voids, not filled.
    assert len(rs._voids(changed, SETTINGS)) == 2


def test_check_change_refuses_filled_voids_slivers_and_preserved_zones():
    original = _tongue()
    filled = original.union(box(30, 30, 170, 270))
    assert "comblerait" in rs.check_change(original, filled, SETTINGS)
    sliver = original.union(box(30, 205, 170, 268))
    assert "trop petit" in rs.check_change(original, sliver, SETTINGS)
    step = {"kind": "bridge", "points": [[100, 200], [100, 270]], "width_mm": 12.0, "fillet_radius_mm": 0.0}
    changed = rs.apply_steps(original, [step], SETTINGS)
    assert "protégée" in rs.check_change(original, changed, SETTINGS, box(90, 230, 110, 240))


def test_candidates_start_from_the_mobile_tip_and_reach_stiffer_metal():
    original = _tongue()
    solve = _fake_factory()(None, None, "calculix")
    field = rs._field(solve(original, 4.0, "reference"))
    candidates = rs.generate_candidates(original, field, SETTINGS)
    bridges = [c for c in candidates if c["kind"] == "bridge"]
    assert bridges and {c["kind"] for c in candidates} == {"bridge", "fillet", "thicken"}
    start, end = np.array(bridges[0]["points"][0]), np.array(bridges[0]["points"][1])
    assert np.hypot(*(start - TIP)) < 30
    u = field["u"][field["tree"].query([start, end])[1]]
    assert u[1] <= 0.7 * u[0]


def test_greedy_search_accepts_the_best_screened_candidate_then_verifies():
    original = _tongue()
    calls = []
    found = rs.search(
        original,
        SETTINGS,
        _fake_factory(calls)(None, None, "calculix"),
        analyze=_analyze,
        target_mm=0.2,
        max_rounds=3,
        candidates_per_round=4,
        screen_mesh_mm=6.0,
        verify_meshes_mm=(4.0,),
    )
    report = found["report"]
    assert found["steps"] and report["final_screen_mm"] < report["baseline_screen_mm"]
    assert report["stop_reason"] == "target_reached" and report["meets_target"] is True
    accepted = [r["accepted"] for r in report["rounds"] if r["accepted"]]
    assert len(accepted) == len(found["steps"])
    assert {mesh for label, mesh in calls if label.startswith("verification")} == {4.0}
    (check,) = report["verification"]
    assert check["final_mm"] < check["baseline_mm"] and check["improvement_percent"] > 0
    # The kept geometry is exactly what the serialised steps rebuild.
    rebuilt = rs.apply_steps(original, rs.validate_steps(found["steps"], SETTINGS), SETTINGS)
    assert rebuilt.symmetric_difference(found["geometry"]).area < 1e-9


def test_search_without_gain_writes_nothing_and_says_so():
    def flat(geometry, mesh_mm, label):
        nodes = np.array([[100.0, 200.0], [50.0, 50.0]])
        return {"max_displacement_mm": 0.3, "nodes": nodes, "uz": np.array([-0.3, -0.01]), "summary": None}

    with pytest.raises(InputError, match="Aucun renfort"):
        rs.search(_tongue(), SETTINGS, flat, analyze=_analyze, max_rounds=2, verify_meshes_mm=(4.0,))


def test_new_cutting_findings_reject_a_candidate():
    original = _tongue()

    def strict(geometry):
        return {"findings": [] if geometry.equals(original) else [{"code": "CUT_DENSITY", "severity": "warning"}]}

    with pytest.raises(InputError, match="Aucun renfort"):
        rs.search(
            original,
            SETTINGS,
            _fake_factory()(None, None, "calculix"),
            analyze=strict,
            max_rounds=1,
            verify_meshes_mm=(4.0,),
        )


def _project(tmp_path):
    svg = tmp_path / "langue.svg"
    _svg(svg)
    root = tmp_path / "projet"
    projects.new_project(
        root,
        svg,
        {
            "panel_width_mm": 200.0,
            "panel_height_mm": 300.0,
            "thickness_mm": 3.0,
            "ligament_alert_mm": 10.0,
            "hole_alert_mm": 3.0,
        },
    )
    projects.analyze_project(root)
    return root


def test_project_search_writes_an_ordinary_proposal_that_applies(tmp_path):
    root = _project(tmp_path)
    snapshot = projects.snapshot(root)
    revision = next(r for r in snapshot["project"]["revisions"] if r["id"] == snapshot["project"]["active_revision"])
    original = wkt.loads((root / revision["directory"] / "panel-01.wkt").read_text())
    messages = []
    proposal = rs.search_project(
        root,
        1,
        target_mm=0.2,
        max_rounds=2,
        verify_mesh_mm=4.0,
        screen_mesh_mm=6.0,
        solver_factory=_fake_factory(original=original),
        emit=messages.append,
    )
    assert proposal["operation"] == "reinforcement_set" and proposal["purpose"] == "proposal_only_not_applied"
    assert proposal["removed_metal_mm2"] <= rs.REMOVED_TOLERANCE_MM2 and proposal["added_metal_mm2"] > 100
    search = proposal["reinforcement_search"]
    assert search["solver"] == "calculix" and search["work_directory"].startswith("calculations/reinforcement-search-")
    assert (root / search["work_directory"] / "search.json").is_file()
    stored = read_json(root / "proposals" / proposal["id"] / "proposal.json")
    assert stored["reinforcement_search"]["verification"] == search["verification"]
    assert any("Tour 1" in m["message"] for m in messages)
    # The proposal replays through transform_panel and applies like any correction.
    preview = corrections.preview(root, 1, "reinforcement_set", proposal["parameters"])
    assert abs(preview["added_metal_mm2"] - proposal["added_metal_mm2"]) < 1e-6
    applied = corrections.apply(root, proposal["id"])
    assert applied["project"]["active_revision"] != revision["id"]


def test_reinforcement_set_refuses_unknown_parameters_and_removal(tmp_path):
    original = _tongue()
    step = {"kind": "bridge", "points": [[100, 200], [100, 270]], "width_mm": 12.0, "fillet_radius_mm": 5.0}
    changed = corrections.transform_panel(original, SETTINGS, "reinforcement_set", {"steps": [step]})
    assert changed.area > original.area
    with pytest.raises(InputError, match="inconnus"):
        corrections.transform_panel(original, SETTINGS, "reinforcement_set", {"steps": [step], "x": 1})
    with pytest.raises(InputError, match="protégée"):
        corrections.transform_panel(
            original, SETTINGS, "reinforcement_set", {"steps": [step], "preserved_zones": [[90, 230, 20, 10]]}
        )


def test_denser_cut_is_an_aggravation_only_when_already_over_threshold():
    def analysis(density, codes=()):
        return {
            "findings": [{"code": c} for c in codes],
            "metrics": {"flatness": {"max_local_cut_density_m_per_m2": density}},
        }

    assert rs.aggravation(analysis(60.8, ["CUT_DENSITY"]), analysis(62.0, ["CUT_DENSITY"])).startswith("Densité")
    assert rs.aggravation(analysis(50.0), analysis(55.0)) is None
    assert rs.aggravation(analysis(60.8, ["CUT_DENSITY"]), analysis(59.0)) is None
    assert "CUTOUT_TIP" in rs.aggravation(analysis(50.0), analysis(50.0, ["CUTOUT_TIP"]))


def test_offset_and_fill_steps_are_validated_and_bounded():
    original = _tongue()
    steps = rs.validate_steps([{"kind": "offset", "amount_mm": 0.3}, {"kind": "fill", "point": [50, 250]}], SETTINGS)
    with pytest.raises(InputError, match="petites ouvertures|moins de"):
        rs.apply_steps(original, steps, SETTINGS)  # the U opening is far above 0.5 % of the panel
    with pytest.raises(InputError, match="champs"):
        rs.validate_steps([{"kind": "offset", "amount_mm": 0.3, "x": 1}], SETTINGS)
    with pytest.raises(InputError):
        rs.validate_steps([{"kind": "offset", "amount_mm": 5}], SETTINGS)
    holed = original.difference(box(150, 280, 160, 290))
    filled = rs.apply_steps(holed, rs.validate_steps([{"kind": "fill", "point": [155, 285]}], SETTINGS), SETTINGS)
    assert filled.symmetric_difference(original).area < 1e-6
    assert "comblerait" in rs.check_change(holed, filled, SETTINGS)
    assert rs.check_change(holed, filled, SETTINGS, allowed_fills=1) is None
    replay = corrections.transform_panel(
        holed, SETTINGS, "reinforcement_set", {"steps": [{"kind": "fill", "point": [155, 285]}]}
    )
    assert replay.symmetric_difference(original).area < 1e-6
    grown = rs.apply_steps(original, rs.validate_steps([{"kind": "offset", "amount_mm": 0.3}], SETTINGS), SETTINGS)
    assert original.difference(grown).area <= rs.REMOVED_TOLERANCE_MM2 and grown.area > original.area + 100


def test_badness_counts_findings_then_threshold_excess():
    def analysis(*findings):
        return {"findings": list(findings)}

    density = {
        "code": "CUT_DENSITY",
        "severity": "warning",
        "evidence": {"cut_density_m_per_m2": 61.0, "threshold_m_per_m2": 60.0},
    }
    lighter = {**density, "evidence": {"cut_density_m_per_m2": 60.5, "threshold_m_per_m2": 60.0}}
    error = {"code": "DISCONNECTED_METAL", "severity": "error", "evidence": {}}
    ignored = {"code": "BRIEF_SETTINGS_CHANGED", "severity": "warning", "evidence": {}}
    assert rs.badness(analysis(lighter)) < rs.badness(analysis(density))
    assert rs.badness(analysis()) < rs.badness(analysis(lighter)) < rs.badness(analysis(error))
    assert rs.badness(analysis(ignored)) == (0, 0, 0.0)


def test_repair_candidates_target_each_finding():
    original = _tongue()
    thin = {
        "code": "THIN_METAL",
        "severity": "warning",
        "position_mm": [100, 120],
        "evidence": {"measured_width_mm": 7.0, "threshold_mm": 8.0},
    }
    open_area = {
        "code": "OPEN_AREA",
        "severity": "warning",
        "position_mm": [100, 150],
        "evidence": {"open_area_percent": 51.0, "threshold_percent": 50.0},
    }
    candidates = rs.repair_candidates(original, {"findings": [thin, open_area]}, SETTINGS)
    thickens = [c for c in candidates if c["kind"] == "thicken"]
    assert thickens and all(c["center"] == [100, 120] for c in thickens)
    assert min(c["amount_mm"] for c in thickens) == pytest.approx(0.7)
    assert [c["kind"] for c in candidates].count("offset") == 2
    assert any(c["kind"] == "fillet" and c["radius_mm"] > 150 for c in candidates)
    assert rs.validate_steps(candidates, SETTINGS)


def test_search_repairs_cutting_warnings_without_raising_the_deflection():
    original = _tongue()

    def analyze(geometry):
        # Open area above a threshold that 300 mm² of extra metal clears.
        open_percent = 100 * (1 - geometry.area / 60000)
        threshold = 100 * (1 - (original.area + 300) / 60000)
        findings = []
        if open_percent > threshold:
            findings.append(
                {
                    "code": "OPEN_AREA",
                    "severity": "warning",
                    "position_mm": [100, 150],
                    "evidence": {"open_area_percent": open_percent, "threshold_percent": threshold},
                }
            )
        return {"findings": findings}

    found = rs.search(
        original,
        SETTINGS,
        _fake_factory()(None, None, "calculix"),
        analyze=analyze,
        target_mm=1.0,  # already met: only the repair phase adds metal
        max_rounds=2,
        candidates_per_round=3,
        verify_meshes_mm=(4.0,),
    )
    repair = found["report"]["repair"]
    assert found["report"]["stop_reason"] == "target_reached" and found["report"]["rounds"] == []
    assert repair["findings_before"] == ["OPEN_AREA"] and repair["findings_after"] == []
    assert repair["stop_reason"] == "resolved" and repair["allowed_mm"] == 1.0
    accepted = [r["accepted"] for r in repair["rounds"] if r["accepted"]]
    assert accepted and len(found["steps"]) == len(accepted)
    assert found["report"]["final_screen_mm"] <= repair["allowed_mm"]
    assert found["geometry"].area >= original.area + 300


def test_search_can_be_limited_to_stiffness():
    found = rs.search(
        _tongue(),
        SETTINGS,
        _fake_factory()(None, None, "calculix"),
        analyze=_analyze,
        target_mm=0.2,
        max_rounds=2,
        verify_meshes_mm=(4.0,),
        repair=False,
    )
    assert "repair" not in found["report"]


def _dumbbell():
    """Two square openings joined by a 2 mm wide, 6 mm long neck."""
    opening = box(40, 100, 90, 150).union(box(90, 124, 96, 126)).union(box(96, 100, 146, 150))
    return box(0, 0, 200, 300).difference(opening)


def test_a_cutout_neck_is_closed_by_a_bridge_across_it():
    shape = _dumbbell()
    neck = {"code": "CUTOUT_NECK", "severity": "warning", "position_mm": [93, 125], "evidence": {}}
    candidates = rs.repair_candidates(shape, {"findings": [neck]}, SETTINGS)
    bridges = [c for c in candidates if c["kind"] == "bridge"]
    assert [(c["width_mm"], c["fillet_radius_mm"]) for c in bridges] == [(12.5, 1.8), (12.5, 3.0), (15.0, 1.8), (15.0, 3.0)]
    # The chord is the shortest crossing: across the 2 mm neck, not along it.
    (x1, y1), (x2, y2) = bridges[0]["points"]
    assert abs(x1 - 93) < 1e-6 and abs(x2 - 93) < 1e-6 and abs(abs(y2 - y1) - 2.0) < 1e-6
    changed = rs.apply_steps(shape, rs.validate_steps([bridges[0]], SETTINGS), SETTINGS)
    voids = [v for v in rs._voids(changed, SETTINGS) if v.intersects(box(40, 100, 146, 150))]
    assert len(voids) == 2 and rs.check_change(shape, changed, SETTINGS) is None
    # A neck position on metal has no chord: the generic rounding is proposed instead.
    on_metal = {**neck, "position_mm": [10, 10]}
    assert {c["kind"] for c in rs.repair_candidates(shape, {"findings": [on_metal]}, SETTINGS)} == {"fillet", "thicken"}


def test_model_geometry_drops_near_collinear_vertices_only():
    xs = np.linspace(20, 180, 4001)
    wavy = [(x, 50 + 0.002 * (-1) ** i) for i, x in enumerate(xs)]
    opening = Polygon(wavy + [(180, 250), (20, 250)])
    shape = box(0, 0, 200, 300).difference(opening)
    model = rs.model_geometry(shape)
    assert len(model.interiors[0].coords) < 10 < len(shape.interiors[0].coords)
    assert model.symmetric_difference(shape).area < 1.0 and model.is_valid


def test_mesh_plan_keeps_bench_sizes_and_coarsens_large_panels():
    # The bench (5 000 MB) measured k = 2.6 at fine sizes: 70 151 triangles at 2 mm.
    bench = rs.mesh_plan(
        110_000.0, {"screen": 6.0, "verify": 3.0, "confirm": 2.0}, 200_000, 5000, count=lambda h: int(2.6 * 110_000 / h**2)
    )
    assert bench["used_mm"] == {"screen": 6.0, "verify": 3.0, "confirm": 2.0} and bench["adjustments"] == []
    # 900 x 1800 mm catalogue ramures: 0.64 m² of metal.
    large = rs.mesh_plan(635_536.0, {"screen": 6.0, "verify": 3.0, "confirm": 2.0}, 200_000, 5000)
    assert large["used_mm"] == {"screen": 9.5, "verify": 7.0, "confirm": 6.0}
    assert [a["stage"] for a in large["adjustments"]] == ["screen", "verify", "confirm"]
    for stage, size in large["used_mm"].items():
        assert rs.TRIANGLES_PER_AREA * 635_536 / size**2 <= rs.triangle_budget(stage, 200_000, 5000)
    # A confirmation that cannot be finer than the verification is dropped and said so.
    coarse = rs.mesh_plan(635_536.0, {"screen": 6.0, "verify": 4.0, "confirm": 7.5}, 200_000)
    assert "confirm" not in coarse["used_mm"] and coarse["adjustments"][-1]["used_mm"] is None
    with pytest.raises(InputError, match="trop grand"):
        rs.mesh_plan(40_000_000.0, {"screen": 6.0, "verify": 3.0}, 200_000)
    # The project default of 3 072 MB caps every run near 46 000 triangles.
    assert rs.triangle_budget("confirm", 200_000, 3072) == 46080


def test_mesh_plan_keeps_a_size_only_once_its_real_mesh_fits():
    probes = []

    def count(size):
        probes.append(size)
        return int(7.5 * 635_536 / size**2)

    plan = rs.mesh_plan(635_536.0, {"screen": 6.0, "verify": 3.0}, 200_000, 3072, count=count)
    used = plan["used_mm"]
    assert all(7.5 * 635_536 / used[s] ** 2 <= rs.triangle_budget(s, 200_000, 3072) for s in used)
    assert used["screen"] == 13.0 and probes[0] == 7.5 and plan["measured_triangles"]["7.5"] > 30_000
    with pytest.raises(InputError, match="mémoire"):
        rs.mesh_plan(635_536.0, {"screen": 6.0, "verify": 3.0}, 200_000, 3072, count=lambda size: 10**9)


def test_project_search_announces_coarser_meshes_before_calculating(tmp_path, monkeypatch):
    root = _project(tmp_path)
    monkeypatch.setitem(rs.MESH_BUDGETS, "screen", 1000)
    messages, calls = [], []
    proposal = rs.search_project(
        root,
        1,
        target_mm=0.2,
        max_rounds=1,
        verify_mesh_mm=12.0,
        screen_mesh_mm=6.0,
        solver_factory=_fake_factory(calls=calls),
        emit=messages.append,
    )
    plan = proposal["reinforcement_search"]["mesh_plan"]
    used = plan["used_mm"]["screen"]
    assert used > 6.0 and calls[0] == ("reference", used)
    assert messages[1]["message"].startswith("Maille de criblage portée de 6 à")


def test_kept_runs_lose_only_regenerable_solver_files(tmp_path):
    run = tmp_path / "run"
    (run / "decks" / "calculix").mkdir(parents=True)
    (run / "decks" / "calculix" / "panel.frd").write_bytes(b"x" * 100)
    (run / "mesh-attempt-1").mkdir()
    (run / "mesh-attempt-1" / "mesh.msh").write_bytes(b"y" * 10)
    (run / "fields.json").write_text("{}")
    for keep in ("run.json", "manifest.json", "samples.json", "report.html"):
        (run / keep).write_text("{}")
    assert rs._prune(run) == 112
    assert sorted(p.name for p in run.iterdir()) == ["manifest.json", "pruned.json", "report.html", "run.json", "samples.json"]
    assert [r["path"] for r in read_json(run / "pruned.json")["removed"]] == ["decks", "fields.json", "mesh-attempt-1"]


def test_an_unreachable_open_area_leaves_the_drawing_to_the_stiffness_steps():
    original = _tongue()

    def analyze(geometry):
        # Far over the threshold: every repair helps a little, none can clear it.
        open_percent = 100 * (1 - geometry.area / 60000)
        return {
            "findings": [
                {
                    "code": "OPEN_AREA",
                    "severity": "warning",
                    "position_mm": [100, 150],
                    "evidence": {"open_area_percent": open_percent, "threshold_percent": 5.0},
                }
            ]
        }

    found = rs.search(
        original,
        SETTINGS,
        _fake_factory()(None, None, "calculix"),
        analyze=analyze,
        max_rounds=1,
        verify_meshes_mm=(4.0,),
    )
    repair = found["report"]["repair"]
    # Repairs shrank the excess without lifting the finding: they are all undone.
    assert repair["trimmed_rounds"] and repair["findings_after"] == ["OPEN_AREA"]
    assert [s["kind"] for s in found["steps"]] == ["bridge"]
    reasons = [c["reason"] for r in repair["rounds"] for c in r["candidates"]]
    assert "Correction déjà appliquée." in reasons


def test_steps_go_around_protected_zones_instead_of_being_refused():
    original = _tongue()
    for step, zone in (
        ({"kind": "offset", "amount_mm": 1.0}, box(30, 150, 70, 210)),  # opening and frame edge
        # The zone covers one of the two opening corners the fillet rounds.
        ({"kind": "fillet", "center": [30, 270], "radius_mm": 30, "fillet_radius_mm": 6}, box(20, 240, 32, 280)),
        ({"kind": "thicken", "center": [80, 190], "radius_mm": 30, "amount_mm": 3}, box(60, 150, 90, 210)),
    ):
        free = rs.apply_steps(original, rs.validate_steps([step], SETTINGS), SETTINGS)
        kept = rs.apply_steps(original, rs.validate_steps([step], SETTINGS), SETTINGS, zone)
        assert free.difference(original).intersection(zone).area > 1, step["kind"]
        assert kept.symmetric_difference(original).intersection(zone).area < 1e-6, step["kind"]
        assert kept.difference(original).area > 1, step["kind"]
        assert rs.check_change(original, kept, SETTINGS, zone) != "Le renfort modifierait une zone de dessin protégée."


def test_a_protected_opening_is_never_filled_or_crossed():
    holed = _tongue().difference(box(150, 280, 160, 290))
    fill = rs.validate_steps([{"kind": "fill", "point": [155, 285]}], SETTINGS)
    with pytest.raises(InputError, match="protégée"):
        rs.apply_steps(holed, fill, SETTINGS, box(158, 270, 175, 295))
    bridge = rs.validate_steps(
        [{"kind": "bridge", "points": [[100, 200], [100, 270]], "width_mm": 12.0, "fillet_radius_mm": 5.0}], SETTINGS
    )
    with pytest.raises(InputError, match="traverse"):
        rs.apply_steps(_tongue(), bridge, SETTINGS, box(90, 230, 110, 240))
    # Only the bridge's fillets reach this zone: they are trimmed, the bridge stays.
    trimmed = rs.apply_steps(_tongue(), bridge, SETTINGS, box(60, 255, 92, 270))
    assert trimmed.symmetric_difference(_tongue()).intersection(box(60, 255, 92, 270)).area < 1e-6
    assert trimmed.area > _tongue().area + 700


def test_project_search_leaves_protected_zones_untouched_once_applied(tmp_path):
    root = _project(tmp_path)
    snapshot = projects.snapshot(root)
    revision = next(r for r in snapshot["project"]["revisions"] if r["id"] == snapshot["project"]["active_revision"])
    original = wkt.loads((root / revision["directory"] / "panel-01.wkt").read_text())
    zone = [60.0, 150.0, 30.0, 60.0]
    proposal = rs.search_project(
        root,
        1,
        target_mm=0.2,
        max_rounds=2,
        verify_mesh_mm=4.0,
        screen_mesh_mm=6.0,
        preserved_zones=[zone],
        solver_factory=_fake_factory(original=original),
    )
    assert proposal["parameters"]["preserved_zones"] == [zone]
    applied = corrections.apply(root, proposal["id"])
    after = next(r for r in applied["project"]["revisions"] if r["id"] == applied["project"]["active_revision"])
    changed = wkt.loads((root / after["directory"] / "panel-01.wkt").read_text())
    protected = box(zone[0], zone[1], zone[0] + zone[2], zone[1] + zone[3])
    assert changed.area > original.area + 100
    assert changed.symmetric_difference(original).intersection(protected).area < 1e-6
