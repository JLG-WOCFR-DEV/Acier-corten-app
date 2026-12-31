import numpy as np
import pytest
import shapely
from oxypanel import projects
from oxypanel.view3d import project_view, mesh_payload, result_payload, tile_polygons, STANDARD_GRAVITY, TILE_MM
from oxypanel.model import InputError
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import read_json, write_json


def fixture():
    mesh = {"nodes": {"10": [0, 0, 0], "20": [10, 0, 0], "30": [0, 20, 0]}, "triangles": [[10, 20, 30]]}
    fields = {
        "nodes_mm": mesh["nodes"],
        "displacements_mm": {n: [0, 0, 0.1] for n in mesh["nodes"]},
        "stresses": {
            "components": ["NXX", "NYY", "NXY", "MXX", "MYY", "MXY", "QX", "QY"],
            "values": {n: [20, 0, 0, 4, 0, 0, 0, 0] for n in mesh["nodes"]},
            "method": "test DKT",
        },
    }
    return mesh, fields


def test_dkt_separate_faces_and_connectivity():
    mesh, fields = fixture()
    payload = mesh_payload(mesh, fields, "aster", 2)
    # Membrane 20/2=10 MPa, bending ±6*4/2²=±6 MPa.
    assert payload["stress"]["top_MPa"] == pytest.approx([16] * 3)
    assert payload["stress"]["bottom_MPa"] == pytest.approx([4] * 3)
    assert payload["triangles"] == [[0, 1, 2]]
    assert payload["stress"]["max_MPa"] == 16
    fields["stresses"]["values"]["20"][0] = float("nan")
    with pytest.raises(InputError, match="non fini"):
        mesh_payload(mesh, fields, "aster", 2)


def test_s6_envelope_uses_tensor_von_mises_not_component_max():
    mesh, fields = fixture()
    fields["stresses"] = {
        "components": ["sxx", "syy", "szz", "sxy", "sxz", "syz"],
        "values": {f"1:{p}": [100, 100, 100, 0, 0, 0] for p in range(1, 10)},
        "method": "S6",
    }
    fields["stresses"]["values"]["1:9"] = [0, 0, 0, 10, 0, 0]
    payload = mesh_payload(mesh, fields, "calculix", 2)
    assert payload["stress"]["element_MPa"] == pytest.approx([np.sqrt(3) * 10])
    del fields["stresses"]["values"]["1:1"]
    with pytest.raises(InputError, match="incomplets"):
        mesh_payload(mesh, fields, "calculix", 2)


def test_geometry_preserves_holes_y_flip_and_mass_without_solver(tmp_path):
    source = tmp_path / "drawing.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path fill-rule="evenodd" d="M0 0H100V200H0Z M20 20H40V50H20Z"/></svg>'
    )
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    snap = projects.analyze_project(root)
    data = project_view(root, 1)
    assert len(data["polygons"]) == 1 and len(data["polygons"][0]["holes"]) == 1
    assert sorted({p[1] for p in data["polygons"][0]["holes"][0]}) == [150, 180]

    def shape(rings):
        return shapely.Polygon(rings["outer"], rings["holes"])

    tiles = data["tiles"]
    assert tiles["size_mm"] == TILE_MM and tiles["x_mm"] == [0, 100] and tiles["y_mm"] == [0, 100, 200]
    assert (
        shapely.union_all([shape(t) for t in tiles["polygons"]]).symmetric_difference(shape(data["polygons"][0])).area
        < 1e-6
    )
    # The same asymmetric opening stays in SVG Y down for editing, and is
    # reflected once into Y up for both mechanical presentation and DXF.
    from oxypanel.dxf import write_dxf, read_dxf
    from shapely import wkt
    import ezdxf

    revision = root / snap["project"]["revisions"][-1]["directory"]
    geometry = wkt.loads((revision / "panel-01.wkt").read_text())
    target = tmp_path / "coordinates.dxf"
    write_dxf(target, geometry, 200)
    contours = [list(entity.get_points("xy")) for entity in ezdxf.readfile(target).modelspace()]
    assert any((20, 180) in ring and (40, 150) in ring for ring in contours)
    assert geometry.equals(read_dxf(target, 200))
    assert data["mass_kg"] == pytest.approx((20000 - 600) * 3 * 7850 * 1e-9)
    assert data["weight_N"] == pytest.approx(data["mass_kg"] * STANDARD_GRAVITY)
    assert "stress" not in data
    assert data["revision_id"] == snap["project"]["active_revision"]
    project = snap["project"]
    project["settings"]["thickness_mm"] = 4
    projects.configure(root, project["settings"], project["mechanical"], project["raster"])
    old = project_view(root, 1)
    assert not old["current"] and old["thickness_mm"] == 3
    with pytest.raises(InputError):
        project_view(root, 2)
    with pytest.raises(InputError, match="absent"):
        project_view(root, 1, "not-a-calculation")


def test_tiles_cover_a_dense_plate_exactly_and_stay_inside_their_cells():
    width, height = 900, 1800
    holes = [
        shapely.Point((i + 0.5) * width / 57, (j + 0.5) * height / 117).buffer(5, quad_segs=4).exterior.coords
        for i in range(57)
        for j in range(117)
    ]
    plate = shapely.Polygon([(0, 0), (width, 0), (width, height), (0, height)], holes)
    # A second, separate piece crossing a grid line checks multi-part geometry too.
    geometry = shapely.MultiPolygon([plate, shapely.box(1000, 140, 1100, 170)])
    pieces, xs, ys = tile_polygons(geometry)
    assert len(xs) == 9 and len(ys) == 13 and np.allclose(np.diff(xs), 1100 / 8) and np.allclose(np.diff(ys), 1800 / 12)
    assert all(p.geom_type == "Polygon" and p.is_valid for p in pieces)
    assert shapely.union_all(pieces).symmetric_difference(geometry).area < 1e-6
    assert abs(sum(p.area for p in pieces) - geometry.area) < 1e-6
    for p in pieces:
        x0, y0, x1, y1 = p.bounds
        i = np.searchsorted(xs, (x0 + x1) / 2) - 1
        j = np.searchsorted(ys, (y0 + y1) / 2) - 1
        assert xs[i] - 1e-9 <= x0 and x1 <= xs[i + 1] + 1e-9 and ys[j] - 1e-9 <= y0 and y1 <= ys[j + 1] + 1e-9
    # Pieces only meet along the grid: their overlap has no area.
    assert sum(p.area for p in pieces) - shapely.union_all(pieces).area < 1e-6
    assert sum(len(p.interiors) for p in pieces) < 6669


def save_result(folder):
    folder.mkdir(parents=True)
    mesh, fields = fixture()
    write_json(folder / "mesh.json", mesh)
    write_json(folder / "fields.json", fields)
    write_json(
        folder / "run.json",
        {
            "execution_status": "completed",
            "solver": "aster",
            "numerical_status": "insufficient",
            "qualification_status": "not_evaluated",
            "physical_sha256": "example",
            "artifacts": {"mesh": "mesh.json", "fields": "fields.json"},
            "case": {"width_mm": 10, "height_mm": 20, "thickness_mm": 2, "loads": {"gravity_m_s2": [0, -9.81, 0]}},
            "results": {"mass_kg": 0.00157, "max_von_mises_MPa": 16, "max_displacement_mm": 0.1},
        },
    )
    manifest(folder)


def test_manifest_completeness_and_results_not_silently_replaced(tmp_path):
    folder = tmp_path / "run"
    save_result(folder)
    view = result_payload(folder)
    assert view["numerical_status"] == "insufficient"
    assert view["peak_normal"] == {"position_mm": [0, 0, 0], "signed_mm": 0.1, "displacement_mm": [0, 0, 0.1]}
    assert view["load_context"]["status"] == "unavailable"
    assert view["self_weight_force_N"] == pytest.approx([0, -0.00157 * 9.81, 0])
    (folder / "fields.json").write_text("{}")
    with pytest.raises(InputError, match="modifié"):
        result_payload(folder)


def test_study_selects_final_level_and_refuses_incomplete_study(tmp_path):
    from oxypanel.mechanical_case import digest

    source = tmp_path / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 20"><path d="M0 0H10V20H0Z"/></svg>')
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 10, "panel_height_mm": 20, "tolerance_mm": 0.01})
    p = projects.analyze_project(root)["project"]
    folder = root / "calculations" / "test" / "result"
    save_result(folder / "level-1")
    save_result(folder / "level-2")
    study = {
        "execution_status": "completed",
        "numerical_status": "not_converged",
        "runs": [
            {"directory": "level-1", "execution_status": "completed"},
            {"directory": "level-2", "execution_status": "completed"},
        ],
    }
    from oxypanel.mechanical_case import file_digest

    revision = next(item for item in p["revisions"] if item["id"] == p["active_revision"])
    source_sha = file_digest(root / revision["directory"] / "panel-01.wkt")
    case = {
        "width_mm": 10,
        "height_mm": 20,
        "thickness_mm": 2,
        "support": "clamped_perimeter",
        "loads": {"gravity_m_s2": [0, -9.81, 0]},
        "material": {"name": "essai", "qualification": "experimental"},
        "units": "mm,N,MPa,s",
        "source_coordinates": "svg_y_down",
        "source_sha256": source_sha,
    }
    for level in (1, 2):
        run = read_json(folder / f"level-{level}" / "run.json")
        run["case"] = case
        write_json(folder / f"level-{level}" / "run.json", run)
        manifest(folder / f"level-{level}")
    study["solver"] = "aster"
    study["case"] = case
    write_json(folder / "study.json", study)
    manifest(folder)
    write_json(root / "calculations" / "test" / "input-case.json", case)
    p["history"] = [
        {
            "id": "test",
            "panel": 1,
            "directory": "calculations/test",
            "study": True,
            "solver": "aster",
            "revision": p["active_revision"],
            "configuration_sha256": digest({"settings": p["settings"], "mechanical": p["mechanical"]}),
        }
    ]
    projects.save(root, p)
    view = project_view(root, 1, "test")
    assert view["study_level"] == 2
    assert view["numerical_status"] == "not_converged" and view["current"]
    assert view["revision_id"] == p["active_revision"] and view["run_id"] == "test"
    study["execution_status"] = "failed"
    write_json(folder / "study.json", study)
    manifest(folder)
    with pytest.raises(InputError, match="inachevée"):
        project_view(root, 1, "test")


@pytest.mark.docker
def test_real_calculix_project_stress_map_matches_report(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><path d="M0 0H100V200H0Z"/></svg>')
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 100, "panel_height_mm": 200})
    projects.analyze_project(root)
    snap = projects.calculate_project(root, 1, "calculix", study=False)
    run = snap["runs"][0]
    view = project_view(root, 1, run["id"])
    assert view["current"] and view["stress"]["max_MPa"] == pytest.approx(run["results"]["max_von_mises_MPa"])
    assert view["mass_kg"] == pytest.approx(run["results"]["mass_kg"])
