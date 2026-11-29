"""Exercise project/run binding and modal postprocessing with deterministic solver outputs."""

import json
from unittest.mock import patch

from oxypanel import projects
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import write_json


def linear_fixture(case_path, solver, out):
    out.mkdir()
    case = json.loads(case_path.read_text())
    mesh = {
        "coordinates": "mechanical_y_up",
        "nodes": {"1": [0, 0, 0], "2": [100, 0, 0], "3": [0, 100, 0]},
        "triangles": [[1, 2, 3]],
        "groups": {"bottom": [1, 2], "exterior": [1, 2, 3], "cutouts": []},
        "quality": {"geometry_area_mm2": 5000, "passed_basic_checks": True},
    }
    run = {
        "solver": solver,
        "case": case,
        "execution_status": "completed",
        "numerical_status": "satisfactory",
        "results": {},
        "artifacts": {"mesh": "mesh.json"},
    }
    write_json(out / "mesh.json", mesh)
    write_json(out / "run.json", run)
    manifest(out)
    return run


def modal_fixture(folder, solver, resources):
    assert solver == "calculix" and "*BUCKLE" in (folder / "panel.inp").read_text()
    nodes = json.loads((folder / "calculix-nodes.json").read_text())
    rows = ["    2C"]

    def row(tag, xyz):
        return f" -1{int(tag):10d}" + "".join(f"{value:12.5E}" for value in xyz)

    rows.extend(row(tag, xyz) for tag, xyz in nodes.items())
    rows.append(" -3")
    for mode in range(1, 5):
        rows.extend([f"  100CL  1 {mode}.0", " -4 DISP"])
        rows.extend(row(tag, [0, 0, xyz[1] ** mode]) for tag, xyz in nodes.items())
        rows.append(" -3")
    rows.append(" 9999")
    output = folder / "calculix"
    output.mkdir()
    (output / "panel.frd").write_text("\n".join(rows))
    (output / "panel.dat").write_text("\n".join(f"{m} {m}.0" for m in range(1, 5)))
    return {"execution_status": "completed"}


def capture(base, call):
    source = base / "modal.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 300"><path d="M0 0H200V300H0Z"/></svg>')
    root = base / "modal-project"
    project = projects.new_project(root, source, {"panel_width_mm": 200, "panel_height_mm": 300})["project"]
    mechanical = project["mechanical"]
    mechanical["support"] = "clamped_bottom"
    mechanical["loads"].update(pressure_MPa=0, gravity_m_s2=[0, -9.80665, 0])
    projects.configure(root, project["settings"], mechanical, project["raster"])
    projects.analyze_project(root)
    with patch.object(projects, "run_case", linear_fixture):
        run = projects.calculate_project(root, 1, "calculix", study=False)["runs"][0]
    with patch("oxypanel.stability.execute", modal_fixture):
        call("stability_modes", path=str(root), panel=1, run_id=run["id"])
