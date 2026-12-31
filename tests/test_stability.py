import pytest

from oxypanel import stability
from oxypanel.model import InputError


def test_displacements_require_complete_finite_unique_vectors():
    header = " displacements (vx,vy,vz) for set ALLN and time 1.0\n\n"
    row = "    1   0.0 -2.5 0.5\n"

    def read(block):
        return stability._vectors(header + block, "displacements", "ALLN", {1, 2})

    assert read(row + "    2  0 0 0\n")[1][1] == [0, -2.5, 0.5]
    for block in (row, row + row, row + "    2  NaN 0 0\n", row + "    2  0 0\n"):
        assert not read(block)


@pytest.mark.parametrize("amplitude,shape", [(0, "mode_1"), (float("nan"), "mode_1"), (0.4, "unknown")])
def test_invalid_imperfection_is_refused_before_creating_job(tmp_path, amplitude, shape):
    with pytest.raises(InputError):
        stability.study(tmp_path, tmp_path / "job", amplitude, shape)
    assert not (tmp_path / "job").exists()


def test_native_modes_are_bound_to_static_run_and_keep_midside_shapes(tmp_path, monkeypatch):
    from pathlib import Path

    from oxypanel import projects
    from oxypanel.desktop_worker import dispatch
    from oxypanel.mechanical_case import read_json, write_json

    root = tmp_path / "panel"
    p = projects.new_project(root, Path(__file__).parents[1] / "examples/01-solid.svg")["project"]
    mechanical = p["mechanical"]
    mechanical.update(support="clamped_bottom", loads={"pressure_MPa": 0, "gravity_m_s2": [0, -9.80665, 0]})
    projects.configure(root, p["settings"], mechanical, p["raster"])
    projects.analyze_project(root)

    def static_run(case_file, solver, out):
        case = read_json(case_file)
        w, h = case["width_mm"], case["height_mm"]
        out.mkdir()
        write_json(
            out / "mesh.json",
            {
                "quality": {"passed_basic_checks": True, "geometry_area_mm2": w * h},
                "coordinates": "mechanical_y_up",
                "nodes": {1: [0, 0, 0], 2: [w, 0, 0], 3: [0, h, 0], 4: [w, h, 0]},
                "triangles": [[1, 2, 3], [3, 2, 4]],
                "groups": {"bottom": [1, 2], "exterior": [1, 2, 3, 4], "cutouts": []},
            },
        )
        result = {
            "case": case,
            "solver": solver,
            "execution_status": "completed",
            "numerical_status": "satisfactory",
            "results": {},
            "artifacts": {"mesh": "mesh.json"},
        }
        write_json(out / "run.json", result)
        projects.manifest(out)
        return result

    complete = True

    def modal_solve(folder, solver, resources):
        assert solver == "calculix" and "*BUCKLE" in (folder / "panel.inp").read_text()
        nodes = read_json(folder / "calculix-nodes.json")
        dest = folder / solver
        dest.mkdir()
        (dest / "panel.dat").write_text("1 2.5\n2 5.0\n3 7.5\n4 10.0\n")

        def row(tag, a, b, c):
            return f" -1{int(tag):10d}{a:12.5E}{b:12.5E}{c:12.5E}"

        lines = ["    2C", *(row(k, *xy) for k, xy in nodes.items()), " -3"]
        for i in range(1, 5):
            lines.extend([f"  100CL  1  {2.5 * i}", " -4 DISP"])
            lines.extend(row(k, 0, 0, int(k) == i + 4) for k in nodes)
            lines.append(" -3")
        if complete:
            lines.append(" 9999")
        (dest / "panel.frd").write_text("\n".join(lines))
        return {"execution_status": "completed"}

    monkeypatch.setattr(projects, "run_case", static_run)
    monkeypatch.setattr(stability, "execute", modal_solve)
    run = projects.calculate_project(root, 1, "calculix", False)["runs"][0]
    request = dict(operation="stability_modes", path=str(root), panel=1, run_id=run["id"])
    result = dispatch(request)
    assert result["run_id"] == run["id"] and result["revision_id"] == run["revision"]
    assert result["factors"] == [2.5, 5, 7.5]
    assert len(result["triangles"]) == 8 and len(result["points_mm"]) == 9
    assert [mode.index(1.0) for mode in result["normal_modes"]] == [4, 5, 6]
    assert dispatch({**request, "panel": 2})["status"] == "unavailable"
    complete = False
    refused = dispatch(request)
    assert refused["status"] == "unavailable" and "factors" not in refused
    p["settings"]["thickness_mm"] += 1
    projects.configure(root, p["settings"], mechanical, p["raster"])
    with pytest.raises(InputError, match="antérieure"):
        dispatch(request)


@pytest.mark.parametrize(
    ("support", "gravity", "pressure", "application"),
    [
        ("clamped_bottom", [0, -9.80665, 0], 0.0006, "single_static"),
        ("clamped_bottom", [0, 9.80665, 0], 0, "single_static"),
        ("clamped_bottom", [0, -9.80665, 0], 0, "repeated"),
        ("simply_supported_perimeter", [0, 0, -9.80665], 0, "single_static"),
    ],
)
def test_modes_require_upright_static_self_weight(tmp_path, monkeypatch, support, gravity, pressure, application):
    case = dict(
        name="Panel",
        source="panel.wkt",
        width_mm=100,
        height_mm=200,
        thickness_mm=3,
        support=support,
        loads=dict(gravity_m_s2=gravity, pressure_MPa=pressure, application=application),
    )
    monkeypatch.setattr(
        stability,
        "verified_json",
        lambda *_: dict(case=case, execution_status="completed", numerical_status="satisfactory"),
    )
    with pytest.raises(InputError, match="poids propre"):
        stability.study(tmp_path, tmp_path / "modes", 0.4, modes_only=True, include_shapes=True)
    assert not (tmp_path / "modes").exists()


def test_modal_comparison_uses_physical_positions_and_refuses_crossed_or_uncovered_modes():
    import numpy as np
    from oxypanel.modal_convergence import compare_levels

    def surface(points, triangles):
        xy = np.array(points)
        x, y = xy.T
        return dict(points_mm=points, triangles=triangles, normal_modes=[x, y, 1 - x - y])

    coarse = dict(factors=[1, 2, 3], display=surface([[0, 0], [1, 0], [0, 1]], [[0, 1, 2]]))
    fine = dict(
        factors=[1, 2, 4],
        display=surface(
            [[0, 0], [1, 0], [0, 1], [0.5, 0], [0.5, 0.5], [0, 0.5]], [[0, 3, 5], [3, 1, 4], [4, 2, 5], [3, 4, 5]]
        ),
    )
    shapes = fine["display"]["normal_modes"]
    shapes[0] *= -1
    rows = compare_levels(coarse, fine)
    assert [row["mac"] for row in rows] == pytest.approx([1, 1, 1])
    assert [row["passed"] for row in rows] == [True, True, False]
    shapes[0], shapes[1] = shapes[1], shapes[0]
    assert not any(row["passed"] for row in compare_levels(coarse, fine))
    fine["display"]["triangles"] = [[3, 1, 4]]
    assert all(row["mac"] is None and not row["passed"] for row in compare_levels(coarse, fine))


@pytest.mark.docker
def test_refined_buckling_of_upright_strip_against_self_weight_reference(tmp_path, monkeypatch):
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
    out = tmp_path / "modal"
    report = stability.study(static, out, 0.4, modes_only=True, include_shapes=True)
    assert report["convergence"] == "converged"
    assert [row["size_mm"] for row in report["levels"]] == [12, 6, 3]
    assert report["factors"][0] == pytest.approx(251, rel=0.02)  # Greenhill cantilever, 7.837 EI/(q L³)
    assert len(report["display"]["triangles"]) == 4 * report["levels"][-1]["triangles"]
    assert read_json(out / "study.json")["levels"] == report["levels"]

    # Cancelling a later solve must never publish an earlier mesh as the final result.
    execute = stability.execute
    seen = []

    def cancel_second(folder, solver, resources):
        if len(seen) == 2:
            return {"execution_status": "cancelled"}
        return execute(folder, solver, resources)

    monkeypatch.setattr(stability, "execute", cancel_second)
    partial = stability.study(
        static,
        tmp_path / "partial",
        0.4,
        modes_only=True,
        include_shapes=True,
        on_level=lambda level, total: seen.append((level, total)),
    )
    assert seen == [(1, 3), (2, 3)]
    assert partial["buckling_status"] == "cancelled" and partial["failed_level"] == 2
    assert partial["convergence"] == "not_evaluated" and partial["factors"] == []
    assert len(partial["levels"]) == 1 and "display" not in partial
