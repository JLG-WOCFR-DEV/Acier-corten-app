from dataclasses import replace
import pytest
from shapely.geometry import Polygon, box
from shapely import to_wkt
from oxypanel import projects
from oxypanel.contour_order import order_contours
from oxypanel.mechanical import make_mesh, physical_digest
from oxypanel.mechanical_case import MechanicalCase, MeshSettings, Loads, digest, write_json
from oxypanel.model import InputError
from oxypanel.variant_study import _context


def geometries():
    original = Polygon(
        [(0, 0), (100, 0), (100, 200), (0, 200)],
        [list(box(21.123456789012345, 40, 40, 70).exterior.coords), list(box(60, 100, 80, 150).exterior.coords)],
    )

    def shifted(ring):
        points = list(ring.coords)[:-1]
        return list(reversed(points[2:] + points[:2]))

    return original, Polygon(shifted(original.exterior), [shifted(ring) for ring in reversed(original.interiors)])


def sample(mesh=None):
    return MechanicalCase(
        "order", "plate.wkt", 100, 200, 3, "clamped_perimeter", Loads(0.01), mesh=mesh or MeshSettings(size_mm=20)
    )


def test_canonical_order_preserves_geometry_and_full_precision():
    a, b = geometries()
    assert a.wkb != b.wkb and a.equals(b)
    first, evidence = order_contours(a, "canonical_v1")
    second, other = order_contours(b, "canonical_v1")
    assert first.wkb == second.wkb and first.equals(a)
    assert len(first.interiors) == 2
    assert evidence["ordered_wkb_sha256"] == other["ordered_wkb_sha256"]
    assert evidence["input_wkb_sha256"] != other["input_wkb_sha256"]
    assert first.bounds == a.bounds and first.area == a.area
    assert order_contours(first, "canonical_v1")[0].wkb == first.wkb
    assert order_contours(a)[0].wkb == a.wkb
    assert order_contours(b)[0].wkb == b.wkb


def test_geometry_change_is_refused(monkeypatch):
    import oxypanel.contour_order as module

    a, _ = geometries()
    monkeypatch.setattr(module.shapely, "normalize", lambda _: box(*a.bounds))
    with pytest.raises(InputError, match="modifié"):
        order_contours(a, "canonical_v1")


@pytest.mark.parametrize("policy", [None, True, "canonical", "canonical_v2", []])
def test_unknown_policy_refused(policy):
    with pytest.raises(InputError):
        MeshSettings(contour_order=policy)
    with pytest.raises(InputError):
        order_contours(box(0, 0, 1, 1), policy)


def test_old_contract_and_distinct_execution_identity(tmp_path):
    c = sample()
    new = replace(c, mesh=replace(c.mesh, contour_order="canonical_v1"))
    assert c.to_dict()["mesh"] == {
        "size_mm": 20,
        "local_size_mm": None,
        "refine_distance_mm": 20.0,
        "algorithm": 6,
        "max_triangles": 200000,
        "timeout_seconds": 120.0,
        "levels": 3,
        "max_levels": 4,
    }
    assert digest(c.to_dict()) != digest(new.to_dict())
    assert _context(c, "g", "aster", "study")[1] != _context(new, "g", "aster", "study")[1]
    assert physical_digest(c, geometries()[0]) == physical_digest(new, geometries()[0])
    (tmp_path / "plate.wkt").write_text(to_wkt(geometries()[0], rounding_precision=-1))
    write_json(tmp_path / "case.json", new.to_dict())
    assert MechanicalCase.load(tmp_path / "case.json")[0] == new
    assert replace(new.mesh, size_mm=10).contour_order == "canonical_v1"


def test_project_and_variant_keep_ordering_and_invalidate_selection(tmp_path):
    from oxypanel import variant_study
    from test_variant_study import prepared

    root = prepared(tmp_path)
    original = projects.snapshot(root)["project"]
    mechanics = {**original["mechanical"], "mesh": {**original["mechanical"]["mesh"], "contour_order": "canonical_v1"}}
    projects.configure(root, original["settings"], mechanics, original["raster"])
    assert projects.build_case(root, 1)["case"].mesh.contour_order == "canonical_v1"
    response = variant_study.create_from_project(root, 1, "aster", "run", [1, 3])
    key = response["variant_study_id"]

    def row(snapshot):
        return next(s for s in snapshot["variant_studies"] if s["id"] == key)

    assert row(response)["configuration_matches_active"]
    frozen = (root / "variant-studies" / key / "study.json").read_bytes()
    projects.configure(root, original["settings"], original["mechanical"], original["raster"])
    assert not row(projects.snapshot(root))["configuration_matches_active"]
    assert (root / "variant-studies" / key / "study.json").read_bytes() == frozen
    explicit_source = {**original["mechanical"], "mesh": {**original["mechanical"]["mesh"], "contour_order": "source"}}
    projects.configure(root, original["settings"], explicit_source, original["raster"])
    source_study = variant_study.create_from_project(root, 1, "aster", "run", [1, 3])
    source_key = source_study["variant_study_id"]
    assert next(s for s in source_study["variant_studies"] if s["id"] == source_key)["configuration_matches_active"]
    projects.configure(root, original["settings"], original["mechanical"], original["raster"])
    assert next(s for s in projects.snapshot(root)["variant_studies"] if s["id"] == source_key)[
        "configuration_matches_active"
    ]


@pytest.mark.mesh
def test_real_mesh_is_identical_for_equivalent_contour_orders(tmp_path):
    results = []
    for index, geometry in enumerate(geometries()):
        source = tmp_path / f"{index}.wkt"
        source.write_text(to_wkt(geometry, rounding_precision=-1))
        before = source.read_bytes()
        out = tmp_path / f"mesh-{index}"
        out.mkdir()
        mesh, folder = make_mesh(sample(MeshSettings(size_mm=20, contour_order="canonical_v1")), source, out)
        assert source.read_bytes() == before
        assert mesh["quality"]["passed_basic_checks"]
        assert mesh["quality"]["contour_order"]["policy"] == "canonical_v1"
        assert mesh["groups"]["cutouts"] and mesh["groups"]["bottom"]
        assert not set(mesh["groups"]["cutouts"]) & set(mesh["groups"]["exterior"])
        assert (folder / "ordered-contours.wkt").read_text() == to_wkt(
            order_contours(geometry, "canonical_v1")[0], rounding_precision=-1
        )
        results.append(
            {key: mesh[key] for key in ("nodes", "triangles", "groups", "coordinates", "fixed_bottom_nodes")}
        )
    assert results[0] == results[1]
