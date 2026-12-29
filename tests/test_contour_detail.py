from dataclasses import replace
import math

import pytest
import shapely
from shapely.geometry import Polygon, box

from oxypanel import projects
from oxypanel.contour_detail import TOLERANCE_MM, simplify_contours
from oxypanel.mechanical import make_mesh, physical_digest
from oxypanel.mechanical_case import Loads, MechanicalCase, MeshSettings, digest, perforated_mesh
from oxypanel.mechanical_study import sample_positions
from oxypanel.model import InputError
from oxypanel.motif_catalog import SOURCES
from oxypanel.svg import read_svg


def oversampled(points=2000, radius=30):
    """A traced round hole with a 1e-7 mm segment, as found in the Ramures drawing."""
    ring = [
        (50 + radius * math.cos(2 * math.pi * i / points), 100 + radius * math.sin(2 * math.pi * i / points))
        for i in range(points)
    ]
    x, y = ring[0]
    return Polygon(box(0, 0, 100, 200).exterior.coords, [[(x, y), (x, y + 1e-7), *ring[1:]]])


def case(mesh):
    return MechanicalCase("detail", "plate.wkt", 100, 200, 3, "clamped_perimeter", Loads(0.01), mesh=mesh)


def test_simplification_is_bounded_and_recorded():
    geometry = oversampled()
    simplified, record = simplify_contours(geometry, "simplified_v1")
    assert record["applied"] and record["vertices_after"] < record["vertices_before"] / 10
    assert 0 < record["max_deviation_mm"] <= TOLERANCE_MM
    assert shapely.hausdorff_distance(geometry.boundary, simplified.boundary) <= TOLERANCE_MM * 1.001
    assert simplified.bounds == geometry.bounds and len(simplified.interiors) == 1
    assert record["relative_area_change"] == pytest.approx((simplified.area - geometry.area) / geometry.area)


@pytest.mark.parametrize("motif", ["ramures", "ramures-dense", "bambou-dense"])
def test_simplification_does_not_depend_on_where_the_contours_start(motif):
    # Incident of 29 December 2026: another start point pushed GEOS beyond the tolerance and
    # the panel silently fell back to its exact contours, ten times more triangles.
    panel = read_svg(SOURCES / f"atelier-{motif}.svg", 900, 1800)
    settings = set()
    for shift in range(13):
        def turned(ring):
            points = list(ring.coords)[:-1]
            k = shift * len(points) // 13
            return points[k:] + points[:k]

        turned_panel = Polygon(turned(panel.exterior), [turned(ring) for ring in panel.interiors])
        record = simplify_contours(turned_panel, "simplified_v1")[1]
        assert record["applied"], record
        assert record["max_deviation_mm"] <= TOLERANCE_MM * (1 + 1e-9)
        assert record["vertices_after"] < record["vertices_before"] / 1.5
        settings.add(record["simplify_setting_mm"])
    assert settings == {TOLERANCE_MM, TOLERANCE_MM / 2}


def test_exact_stays_the_same_object_and_unknown_policy_is_refused():
    geometry = oversampled()
    assert simplify_contours(geometry)[0] is geometry
    for policy in ("simplified_v2", None, True):
        with pytest.raises(InputError):
            simplify_contours(geometry, policy)
        with pytest.raises(InputError):
            MeshSettings(contour_detail=policy)


@pytest.mark.parametrize(
    "replacement,reason",
    [
        (box(0, 0, 100, 200), "évidements"),
        (Polygon(box(0, 0, 99, 200).exterior.coords, [box(20, 70, 80, 130).exterior.coords]), "dimensions"),
        (Polygon(box(0, 0, 100, 200).exterior.coords, [box(10, 70, 90, 130).exterior.coords]), "surface"),
    ],
)
def test_a_changed_panel_falls_back_to_the_exact_contours(monkeypatch, replacement, reason):
    geometry = oversampled()
    monkeypatch.setattr(shapely, "simplify", lambda *_, **__: replacement)
    kept, record = simplify_contours(geometry, "simplified_v1")
    assert kept is geometry and not record["applied"] and reason in record["reason"]


def test_policy_changes_the_inputs_but_neither_physics_nor_old_cases():
    old, new = case(MeshSettings(size_mm=20)), case(replace(MeshSettings(size_mm=20), contour_detail="simplified_v1"))
    assert "contour_detail" not in old.to_dict()["mesh"]
    assert digest(old.to_dict()) != digest(new.to_dict())
    geometry = oversampled()
    assert physical_digest(old, geometry) == physical_digest(new, geometry)


def test_new_projects_use_the_perforated_mesh(tmp_path):
    source = tmp_path / "plate.svg"
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1800"><path d="M0 0H900V1800H0Z"/></svg>')
    mechanical = projects.new_project(tmp_path / "project", source)["project"]["mechanical"]
    mesh = mechanical["mesh"]
    assert mechanical["resources"]["memory_mb"] == 4096
    assert mesh == perforated_mesh().to_dict()
    assert (mesh["size_mm"], mesh["local_size_mm"]) == (50, 12.5)
    assert (mesh["size_source_policy"], mesh["contour_detail"]) == ("background_field", "simplified_v1")


def test_samples_lie_inside_both_contours():
    exact = box(0, 0, 100, 200)
    meshed = exact.difference(box(40, 90, 60, 110))
    points = sample_positions(case(MeshSettings()), exact, meshed)
    assert [50, 100] in sample_positions(case(MeshSettings()), exact) and [50, 100] not in points


@pytest.mark.mesh
def test_real_mesh_recovers_from_a_microscopic_segment(tmp_path):
    source = tmp_path / "plate.wkt"
    source.write_text(shapely.to_wkt(oversampled(), rounding_precision=-1))
    before = source.read_bytes()
    out = tmp_path / "mesh"
    out.mkdir()
    mesh, folder = make_mesh(case(perforated_mesh(40)), source, out)
    quality = mesh["quality"]
    assert folder.name == "mesh-attempt-1" and quality["passed_basic_checks"] and quality["triangles"] < 2000
    assert quality["contour_detail"]["applied"] and source.read_bytes() == before
