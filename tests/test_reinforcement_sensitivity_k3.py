"""Roadmap K3: strain-energy sensitivity derived from extracted stresses for reinforcement search."""

import numpy as np
import pytest
import shapely
from shapely.geometry import Point, Polygon, box

from oxypanel import reinforcement_search as rs
from oxypanel.model import Settings
from oxypanel.reinforcement_sensitivity import (
    extract_sensitivity,
    local_sensitivity_score,
    rank_sensitivity_regions,
    strain_energy_density_3d,
    strain_energy_density_dkt,
)
from oxypanel.search_resume import ResumeStore

SETTINGS = Settings(panel_width_mm=200, panel_height_mm=300, thickness_mm=3, ligament_alert_mm=10, hole_alert_mm=3)
TIP = (100.0, 200.0)
ROOT = (100.0, 30.0)


def _tongue():
    opening = Polygon([(30, 30), (80, 30), (80, 200), (120, 200), (120, 30), (170, 30), (170, 270), (30, 270)])
    return box(0, 0, 200, 300).difference(opening)


def test_strain_energy_density_3d_matches_analytical_elasticity():
    e_mpa, nu = 200_000.0, 0.3
    stresses = [
        [100.0, 0.0, 0.0, 0.0, 0.0, 0.0],  # uniaxial: s^2 / (2E) = 0.025
        [0.0, 0.0, 0.0, 100.0, 0.0, 0.0],  # pure shear: (1+nu)*tau^2 / E = 0.065
        [100.0, 100.0, 100.0, 0.0, 0.0, 0.0],  # hydrostatic: 3*(1-2nu)*s^2 / (2E) = 0.03
    ]
    w = strain_energy_density_3d(stresses, e_mpa, nu)
    assert w[0] == pytest.approx(0.025, rel=1e-12)
    assert w[1] == pytest.approx(0.065, rel=1e-12)
    assert w[2] == pytest.approx(0.030, rel=1e-12)

    with pytest.raises(ValueError):
        strain_energy_density_3d([[np.nan, 0, 0, 0, 0, 0]], e_mpa, nu)
    with pytest.raises(ValueError):
        strain_energy_density_3d([[10, 0, 0, 0, 0, 0]], -1.0, nu)


def test_strain_energy_density_dkt_matches_membrane_and_bending_theory():
    e_mpa, nu, t = 200_000.0, 0.3, 3.0
    dkt = [
        [300.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],  # Nxx=300 N/mm -> s=100 MPa -> W=0.025
        [0.0, 0.0, 0.0, 150.0, 0.0, 0.0, 0.0, 0.0],  # Mxx=150 N*mm/mm -> W = 6*150^2/(2e5*81)
    ]
    w = strain_energy_density_dkt(dkt, t, e_mpa, nu)
    assert w[0] == pytest.approx(0.025, rel=1e-12)
    assert w[1] == pytest.approx(6.0 * 150.0**2 / (e_mpa * t**4), rel=1e-12)


def test_extract_sensitivity_calculix_and_aster_y_flip_and_fallback():
    mesh = {
        "nodes": {"1": [0.0, 0.0, 0.0], "2": [30.0, 0.0, 0.0], "3": [0.0, 30.0, 0.0], "4": [30.0, 30.0, 0.0]},
        "triangles": [[1, 2, 3], [2, 4, 3]],
    }
    values = {}
    for gp in range(1, 10):
        values[f"1:{gp}"] = [100.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        values[f"2:{gp}"] = [200.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    fields = {"stresses": {"components": ["sxx", "syy", "szz", "sxy", "sxz", "syz"], "values": values}}
    sens = extract_sensitivity(
        fields, mesh, height_mm=100.0, thickness_mm=3.0, e_mpa=200_000.0, poisson=0.3, solver="calculix"
    )
    assert sens is not None and sens["source"] == "calculix_gauss"
    # Triangle 1 centroid in solver coords is (10, 10) -> SVG y-down (10, 90).
    assert sens["points"][0].tolist() == pytest.approx([10.0, 90.0])
    # Triangle 2 has 2x stress -> 4x strain energy density.
    assert sens["energy"][1] == pytest.approx(4.0 * sens["energy"][0], rel=1e-12)

    aster_fields = {
        "nodes_mm": {"1": [10.0, 20.0, 0.0], "2": [50.0, 80.0, 0.0]},
        "stresses": {
            "components": ["NXX", "NYY", "NXY", "MXX", "MYY", "MXY", "QX", "QY"],
            "values": {
                "1": [0, 0, 0, 50.0, 0, 0, 0, 0],
                "2": [0, 0, 0, 150.0, 0, 0, 0, 0],
            },
        },
    }
    aster_sens = extract_sensitivity(
        aster_fields, None, height_mm=100.0, thickness_mm=3.0, e_mpa=200_000.0, poisson=0.3, solver="aster"
    )
    assert aster_sens is not None and aster_sens["source"] == "aster_dkt"
    assert aster_sens["points"][1].tolist() == pytest.approx([50.0, 20.0])
    assert aster_sens["energy"][1] == pytest.approx(9.0 * aster_sens["energy"][0], rel=1e-12)

    # Missing stresses fall back cleanly to None.
    assert (
        extract_sensitivity({}, mesh, height_mm=100.0, thickness_mm=3.0, e_mpa=200_000.0, poisson=0.3, solver="calculix")
        is None
    )


def test_sensitivity_guided_targets_stressed_root_and_beats_tip_baseline_at_equal_calls():
    """Cantilever physics: max displacement is at the free TIP, max strain energy is at the ROOT.
    When bridges cannot cross the wide opening, stiffening the root lowers deflection far more
    than adding metal at the unstressed tip, at the exact same solver call budget."""
    original = _tongue()

    def make_solver(calls):
        def solve(geometry, mesh_mm, label):
            calls.append(label)
            xs = np.arange(5.0, 196.0, mesh_mm)
            ys = np.arange(5.0, 296.0, mesh_mm)
            grid = np.array(np.meshgrid(xs, ys)).reshape(2, -1).T
            nodes = grid[shapely.contains_xy(geometry, grid[:, 0], grid[:, 1])]
            added_root = geometry.difference(original).intersection(Point(ROOT).buffer(45)).area
            added_tip = geometry.difference(original).intersection(Point(TIP).buffer(45)).area
            # Bending compliance drops strongly with root stiffness, barely with tip dead-weight.
            scale = 2.0 / (1.0 + added_root / 180.0 + added_tip / 8000.0)
            uz = -scale * np.exp(-((np.hypot(nodes[:, 0] - TIP[0], nodes[:, 1] - TIP[1]) / 75.0) ** 2))
            # Strain energy concentrates at the bending root (x=100, y=30).
            energy = 0.08 * np.exp(-((np.hypot(nodes[:, 0] - ROOT[0], nodes[:, 1] - ROOT[1]) / 32.0) ** 2))
            return {
                "max_displacement_mm": float(np.abs(uz).max()),
                "nodes": nodes,
                "uz": uz,
                "sensitivity": {"points": nodes, "energy": energy, "peak_energy": float(energy.max()), "source": "test"},
                "summary": {"label": label, "mesh_mm": mesh_mm},
            }

        return solve

    # Check direct candidate targeting first.
    ref_field = rs._field(make_solver([])(original, 6.0, "reference"))
    regions = rank_sensitivity_regions(ref_field["sens_points"], ref_field["sens_energy"], limit=4)
    assert np.hypot(regions[0]["position_mm"][0] - ROOT[0], regions[0]["position_mm"][1] - ROOT[1]) < 15.0
    assert local_sensitivity_score(ref_field["sens_tree"], ref_field["sens_energy"], ref_field["sens_peak"], ROOT) > 0.8

    base_cands = rs.generate_candidates(original, ref_field, SETTINGS, max_bridge_length_mm=20.0, sensitivity_guided=False)
    sens_cands = rs.generate_candidates(original, ref_field, SETTINGS, max_bridge_length_mm=20.0, sensitivity_guided=True)
    base_fillet = next(c for c in base_cands if c["kind"] == "fillet")
    sens_fillet = next(c for c in sens_cands if c["kind"] == "fillet")
    assert np.hypot(base_fillet["center"][0] - TIP[0], base_fillet["center"][1] - TIP[1]) < 25.0
    assert np.hypot(sens_fillet["center"][0] - ROOT[0], sens_fillet["center"][1] - ROOT[1]) < 20.0

    # Equal-budget search comparison: sensitivity beats baseline at the exact same call count.
    calls_base, calls_sens = [], []
    base_found = rs.search(
        original,
        SETTINGS,
        make_solver(calls_base),
        analyze=lambda _g: {"findings": []},
        max_rounds=1,
        candidates_per_round=2,
        screen_mesh_mm=8.0,
        verify_meshes_mm=(6.0,),
        max_bridge_length_mm=20.0,
        min_gain=0.005,
        repair=False,
        alternatives=False,
        sensitivity_guided=False,
    )
    sens_found = rs.search(
        original,
        SETTINGS,
        make_solver(calls_sens),
        analyze=lambda _g: {"findings": []},
        max_rounds=1,
        candidates_per_round=2,
        screen_mesh_mm=8.0,
        verify_meshes_mm=(6.0,),
        max_bridge_length_mm=20.0,
        min_gain=0.005,
        repair=False,
        alternatives=False,
        sensitivity_guided=True,
    )
    assert len(calls_sens) == len(calls_base) == 5
    assert sens_found["report"]["verification"][0]["final_mm"] < base_found["report"]["verification"][0]["final_mm"]


def test_resume_store_preserves_sensitivity_and_reads_legacy_npz(tmp_path):
    store = ResumeStore(tmp_path / "resume", "calculix")
    run_file = tmp_path / "run.json"
    run_file.write_text('{"ok": true}')
    nodes = np.array([[10.0, 20.0], [30.0, 40.0]])
    uz = np.array([-0.5, -1.2])
    sens_pts = np.array([[15.0, 25.0], [35.0, 45.0]])
    sens_w = np.array([0.04, 0.01])
    result = {
        "max_displacement_mm": 1.2,
        "nodes": nodes,
        "uz": uz,
        "summary": {"label": "c1"},
        "sensitivity": {"points": sens_pts, "energy": sens_w, "peak_energy": 0.04, "source": "calculix_gauss"},
    }
    store.save("abc123", result, run_file)
    loaded, _ = store.load("abc123")
    assert loaded["sensitivity"]["source"] == "calculix_gauss"
    assert np.allclose(loaded["sensitivity"]["points"], sens_pts)
    assert np.allclose(loaded["sensitivity"]["energy"], sens_w)

    # Legacy result without sensitivity still loads cleanly with no sensitivity key.
    legacy = {"max_displacement_mm": 1.2, "nodes": nodes, "uz": uz, "summary": {"label": "c2"}}
    store.save("def456", legacy, run_file)
    loaded_legacy, _ = store.load("def456")
    assert "sensitivity" not in loaded_legacy


def test_mechanical_solver_reads_nested_mesh_artifact_for_sensitivity(tmp_path, monkeypatch):
    """Regression guard: mechanical.run_case stores mesh.json inside mesh-attempt-*/mesh.json."""
    from oxypanel import mechanical
    from oxypanel.mechanical_case import MechanicalCase, write_json

    def fake_run_case(case_path, solver, out_dir):
        out_dir = out_dir
        mesh_dir = out_dir / "mesh-attempt-1"
        mesh_dir.mkdir(parents=True)
        write_json(
            mesh_dir / "mesh.json",
            {
                "nodes": {"1": [0.0, 0.0, 0.0], "2": [30.0, 0.0, 0.0], "3": [0.0, 30.0, 0.0]},
                "triangles": [[1, 2, 3]],
            },
        )
        write_json(
            out_dir / "fields.json",
            {
                "nodes_mm": {"1": [0.0, 0.0, 0.0], "2": [30.0, 0.0, 0.0], "3": [0.0, 30.0, 0.0]},
                "displacements_mm": {"1": [0.0, 0.0, -0.1], "2": [0.0, 0.0, -0.2], "3": [0.0, 0.0, -0.3]},
                "stresses": {
                    "components": ["sxx", "syy", "szz", "sxy", "sxz", "syz"],
                    "values": {f"1:{gp}": [100.0, 0.0, 0.0, 0.0, 0.0, 0.0] for gp in range(1, 10)},
                },
            },
        )
        record = {
            "execution_status": "completed",
            "numerical_status": "satisfactory",
            "results": {"max_displacement_mm": 0.3, "mass_kg": 1.0, "balance": {"passed": True}},
            "mesh": {"triangles": 1},
            "artifacts": {"mesh": "mesh-attempt-1/mesh.json", "fields": "fields.json"},
        }
        write_json(out_dir / "run.json", record)
        return record

    monkeypatch.setattr(mechanical, "run_case", fake_run_case)
    case = MechanicalCase.from_dict(
        {
            "name": "nested-mesh-test",
            "source": "source.wkt",
            "width_mm": 100.0,
            "height_mm": 100.0,
            "thickness_mm": 3.0,
            "support": "clamped_bottom",
            "loads": {"gravity_m_s2": [0.0, 0.0, -9.81]},
            "material": {"E_MPa": 200_000.0, "poisson": 0.3, "density_kg_m3": 7850.0},
            "mesh": {"size_mm": 10.0},
            "resources": {},
        }
    )
    work = tmp_path / "work"
    work.mkdir()
    solve = rs.mechanical_solver(case, work, solver="calculix")
    result = solve(box(0, 0, 100, 100), 10.0, "reference")
    assert result["sensitivity"]["source"] == "calculix_gauss"
    assert result["sensitivity"]["energy"][0] == pytest.approx(0.025, rel=1e-12)
