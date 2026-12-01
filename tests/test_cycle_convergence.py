import numpy as np
import pytest

from oxypanel import stability
from oxypanel.cycle_convergence import compare_phases


def test_cycle_compares_vectors_at_common_positions_in_both_phases():
    coarse = dict(points_mm=[[0, 0], [1, 0], [0, 1]], triangles=[[0, 1, 2]])
    fine = dict(
        points_mm=[*coarse["points_mm"], [0.5, 0], [0.5, 0.5], [0, 0.5]],
        triangles=[[0, 3, 5], [3, 1, 4], [4, 2, 5], [3, 4, 5]],
    )
    for surface in (coarse, fine):
        x, y = np.array(surface["points_mm"]).T
        surface["values"] = np.column_stack((x, y, -10 * x, 0 * x, 0 * x, 0 * x))
    peaks = {
        "loaded": dict(peak_resultant_mm=10.05, peak_normal_mm=-10),
        "unloaded": dict(peak_resultant_mm=0, peak_normal_mm=0),
    }
    check = compare_phases(coarse, fine, peaks, peaks)
    assert all(phase["passed"] for phase in check.values())
    assert check["loaded"]["normal_limit_mm"] == pytest.approx(0.5)
    assert check["unloaded"]["vector_limit_mm"] == pytest.approx(0.02)

    # Identical scalar peaks can conceal a reversal of displacement direction.
    fine["values"][:, 2] *= -1
    fine["values"][:, 3] += 0.021
    check = compare_phases(coarse, fine, peaks, peaks)
    assert not check["loaded"]["passed"] and not check["unloaded"]["passed"]
    assert check["unloaded"]["vector_error_mm"] == pytest.approx(0.021)
    fine["triangles"] = fine["triangles"][:1]
    assert compare_phases(coarse, fine, peaks, peaks) is None


@pytest.mark.docker
def test_refined_cycle_uses_one_signed_modal_imperfection_and_requires_both_equilibria(tmp_path, monkeypatch):
    from shapely.geometry import box
    from oxypanel.mechanical import run_study
    from oxypanel.mechanical_case import MechanicalCase, MeshSettings, Loads, read_json, write_json

    (tmp_path / "strip.wkt").write_text(box(0, 0, 30, 400).wkt)
    case = MechanicalCase(
        "Strip",
        "strip.wkt",
        30,
        400,
        3,
        "clamped_bottom",
        Loads(0, gravity_m_s2=(0, -9.80665, 0)),
        mesh=MeshSettings(size_mm=12, max_levels=3),
    )
    write_json(tmp_path / "case.json", case.to_dict())
    static = tmp_path / "static"
    assert run_study(tmp_path / "case.json", "calculix", static)["numerical_status"] == "satisfactory"
    out = tmp_path / "cycle"
    result = stability.study(static, out, -0.4, "mode_1")
    assert result == read_json(out / "study.json")
    assert result["convergence"] == "converged" and result["imperfection_mm"] == -0.4
    assert result["imperfection_reference_mesh_sha256"] == result["levels"][0]["source_mesh_sha256"]
    assert [level["size_mm"] for level in result["levels"]] == [12, 6, 3]
    assert [p.parent.parent.parent.name for p in out.glob("*/flambement/calculix/panel.frd")] == ["level-1"]
    for row in result["levels"]:
        assert all(phase["force_balanced"] for phase in row["phases"].values())
        assert row["phases"]["loaded"]["peak_resultant_mm"] > row["phases"]["unloaded"]["peak_resultant_mm"]
    checks = result["levels"][-1]["stress_checks"]
    assert result["stress_convergence"] == (
        "converged" if all(c["passed"] for c in checks.values()) else "not_converged"
    )
    assert result["levels"][-1]["stress_peaks"]["loaded"]["peak_MPa"] > 0
    assert checks["unloaded"]["passed"]
    assert result["permanent_set"] == "not_computed"

    execute = stability.execute

    def incomplete(folder, solver, resources):
        outcome = execute(folder, solver, resources)
        if folder.parent.name == "level-2":
            dat = folder / solver / "panel.dat"
            dat.write_text(dat.read_text().replace("for set FIXED", "for set OTHER"))
        return outcome

    monkeypatch.setattr(stability, "execute", incomplete)
    result = stability.study(static, tmp_path / "missing", 0.4)
    assert result["stress_convergence"] == "not_evaluated"
    assert result["failed_level"] == 2 and result["unload_status"] == "indeterminate"
    assert result["convergence"] == "not_evaluated" and len(result["levels"]) == 1
