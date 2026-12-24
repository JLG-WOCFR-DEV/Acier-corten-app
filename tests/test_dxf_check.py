"""F4: a file is granted only when each named property of its own bytes matches the nominal piece."""

import json

import ezdxf
import pytest
from shapely.geometry import Point, box
from shapely.ops import unary_union

from oxypanel import dxf_check
from oxypanel.cli import process
from oxypanel.dxf import INNER_LAYER, OUTER_LAYER, write_dxf
from oxypanel.model import InputError, Settings
from oxypanel.svg import write_svg

HEIGHT, TOLERANCE = 1800, 0.15
# Asymmetric on purpose: a mirrored file must differ.
SLOT, HOLE = box(120, 200, 180, 700), Point(600, 400).buffer(40, quad_segs=32)
PLATE = box(0, 0, 900, HEIGHT).difference(unary_union([SLOT, HOLE]))


@pytest.fixture
def path(tmp_path):
    target = tmp_path / "piece.dxf"
    write_dxf(target, PLATE, HEIGHT, arc_tolerance_mm=TOLERANCE / 4)
    return target


def change(path, edit):
    doc = ezdxf.readfile(path)
    edit(doc, doc.modelspace())
    doc.saveas(path)


def inspect(path, plate=PLATE):
    return dxf_check.inspect(path, plate, HEIGHT, TOLERANCE)


def rows(result):
    return {row["id"]: row for row in result["checks"]}


def failed(result):
    assert result["passed"] is False
    return {key: row["detail"] for key, row in rows(result).items() if row["passed"] is False}


def slot(space):
    return next(e for e in space.query("LWPOLYLINE") if e.dxf.layer == INNER_LAYER)


def test_a_faithful_file_passes_each_named_check(path):
    result = inspect(path)
    assert result["passed"] and set(rows(result)) == set(dxf_check.CHECKS)
    assert all(row["passed"] is True for row in result["checks"])
    assert rows(result)["topology"]["detail"] == "1 pièce(s), 2 ouverture(s)"
    assert rows(result)["box"]["detail"] == "900,00 × 1800,00 mm"
    # The proof kept by earlier versions stays readable.
    assert result["topology_before"] == result["topology_after"] == (1, 2)
    json.dumps(result)


def test_a_file_declared_in_inches_is_refused(path):
    change(path, lambda doc, space: setattr(doc, "units", 1))
    found = failed(inspect(path))
    assert found == {"unit": "Fichier en pouces au lieu de millimètres"}


def test_inch_dimensions_declared_as_millimetres_are_named(tmp_path):
    from shapely import affinity

    target = tmp_path / "inches.dxf"
    small = affinity.scale(PLATE, 1 / 25.4, 1 / 25.4, origin=(0, HEIGHT))
    write_dxf(target, small, HEIGHT)
    assert failed(inspect(target))["box"].startswith("Cotes en pouces")


def test_a_contour_drawn_twice_is_located(path):
    change(path, lambda doc, space: space.add_entity(slot(space).copy()))
    result = inspect(path)
    assert failed(result)["duplicates"].startswith("Contour tracé deux fois")
    x, y = rows(result)["duplicates"]["position_mm"]
    assert SLOT.boundary.distance(Point(x, y)) < 0.2
    # What was not reached is said so, never counted as passed.
    assert rows(result)["deviation"]["passed"] is None


def test_an_edge_shared_by_two_contours_is_a_duplicated_line(path):
    change(
        path,
        lambda doc, space: space.add_lwpolyline(
            [(180, 1100), (180, 1600), (260, 1600), (260, 1100)], close=True, dxfattribs={"layer": INNER_LAYER}
        ),
    )
    assert failed(inspect(path))["duplicates"].startswith("Trait commun à deux contours")


def test_a_lost_slot_is_located_where_the_drawing_opens(path):
    change(path, lambda doc, space: space.delete_entity(slot(space)))
    result = inspect(path)
    assert failed(result)["topology"].startswith("1 pièce(s) et 1 ouverture(s) au lieu de 1 et 2")
    assert SLOT.contains(Point(rows(result)["topology"]["position_mm"]))


def test_a_hole_tangent_to_the_edge_is_refused(path):
    change(path, lambda doc, space: space.add_circle((20, 900), 20, dxfattribs={"layer": INNER_LAYER}))
    assert failed(inspect(path))["crossings"].startswith("Deux contours se touchent")


def test_crossing_and_self_crossing_contours_are_named(tmp_path):
    for points, expected in (
        ([(800, 100), (1000, 100), (1000, 300), (800, 300)], "Deux contours se croisent"),
        ([(300, 300), (500, 500), (500, 300), (300, 500)], "Contour qui se croise"),
    ):
        target = tmp_path / "crossing.dxf"
        write_dxf(target, PLATE, HEIGHT)
        change(target, lambda doc, space, p=points: space.add_lwpolyline(p, close=True, dxfattribs={"layer": INNER_LAYER}))
        assert failed(inspect(target))["crossings"].startswith(expected)


@pytest.mark.parametrize("axis, side", [((-1, 1), "gauche-droite"), ((1, -1), "haut-bas")])
def test_a_mirrored_file_is_named_and_its_directions_are_wrong(path, axis, side):
    from ezdxf.math import Matrix44

    turn = Matrix44.scale(*axis, 1) @ Matrix44.translate(900 if axis[0] < 0 else 0, HEIGHT if axis[1] < 0 else 0, 0)

    def mirror(doc, space):
        for entity in list(space):
            layer = entity.dxf.layer
            if entity.dxftype() == "CIRCLE":
                centre = turn.transform(entity.dxf.center)
                space.add_circle((centre.x, centre.y), entity.dxf.radius, dxfattribs={"layer": layer})
            else:
                points = [(*turn.transform((x, y, 0)).vec2, -bulge) for x, y, bulge in entity.get_points("xyb")]
                space.add_lwpolyline(points, format="xyb", close=True, dxfattribs={"layer": layer})
            space.delete_entity(entity)

    change(path, mirror)
    found = failed(inspect(path))
    assert found["deviation"] == f"Dessin en miroir {side}"
    assert "mauvais sens" in found["direction"]


def test_a_symmetric_piece_turned_over_is_caught_by_its_directions(tmp_path):
    plate = box(0, 0, 900, HEIGHT).difference(box(400, 800, 500, 1000))
    target = tmp_path / "symmetric.dxf"
    write_dxf(target, plate, HEIGHT)

    def reverse(doc, space):
        for entity in space:
            entity.set_points(list(reversed(entity.get_points())))

    change(target, reverse)
    assert list(failed(inspect(target, plate))) == ["direction"]


def test_layers_carry_the_cutting_order_and_must_be_visible(path):
    change(path, lambda doc, space: setattr(slot(space).dxf, "layer", OUTER_LAYER))
    found = failed(inspect(path))
    assert list(found) == ["layers"] and f"au lieu de « {INNER_LAYER} »" in found["layers"]
    write_dxf(path, PLATE, HEIGHT)
    change(path, lambda doc, space: doc.layers.get(INNER_LAYER).freeze())
    assert failed(inspect(path)) == {"layers": f"Calque « {INNER_LAYER} » masqué"}


def test_open_contours_and_foreign_entities_are_refused(path):
    change(path, lambda doc, space: setattr(slot(space), "closed", False))
    assert failed(inspect(path))["closed"].startswith("Contour ouvert")
    write_dxf(path, PLATE, HEIGHT)
    change(path, lambda doc, space: space.add_line((0, 0), (10, 10)))
    assert "LINE" in failed(inspect(path))["entities"]


def test_an_unrequested_kerf_offset_is_never_accepted(tmp_path):
    target = tmp_path / "offset.dxf"
    write_dxf(target, PLATE.buffer(0.4, join_style="mitre"), HEIGHT)
    assert failed(inspect(target))["deviation"] == "Contours décalés de 0,40 mm sans consigne de l’atelier"


def test_an_unreadable_file_says_so(tmp_path):
    target = tmp_path / "broken.dxf"
    target.write_bytes(b"not a dxf")
    assert "illisible" in failed(inspect(target))["entities"]


def test_the_refusal_names_the_piece(path):
    change(path, lambda doc, space: setattr(doc, "units", 1))
    with pytest.raises(InputError, match="^Panneau 2 : DXF non relu. Unité : Fichier en pouces"):
        dxf_check.verified(path, PLATE, HEIGHT, TOLERANCE, "Panneau 2")


def test_the_analysis_keeps_the_checks_and_refuses_the_failing_panel(tmp_path, monkeypatch):
    source = tmp_path / "source.svg"
    write_svg(source, PLATE, 900, HEIGHT)
    report = process(source, tmp_path / "ok", Settings())
    assert [row["id"] for row in report["panels"][0]["dxf_roundtrip"]["checks"]] == list(dxf_check.CHECKS)

    def two_layers_swapped(path, geometry, height, arc_tolerance_mm=None):
        write_dxf(path, geometry, height, arc_tolerance_mm)
        change(path, lambda doc, space: [setattr(e.dxf, "layer", OUTER_LAYER) for e in space])

    monkeypatch.setattr("oxypanel.cli.write_dxf", two_layers_swapped)
    with pytest.raises(InputError, match="^Panneau 1 : DXF non relu"):
        process(source, tmp_path / "ko", Settings())


def test_a_revision_older_than_the_checks_still_exports(path):
    settings = Settings()
    recorded = {"passed": True}
    change(path, lambda doc, space: [setattr(e.dxf, "layer", "0") for e in space])
    assert "checks" not in dxf_check.proof(path, PLATE, settings, "Panneau 1", recorded)
    with pytest.raises(InputError, match="calque"):
        dxf_check.proof(path, PLATE, settings, "Panneau 1", {"passed": True, "checks": [{"id": "unit"}]})

