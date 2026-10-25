"""The faster analysis computes the same geometry: exact grouped dilation, unions skipped only when
they change nothing, vectorized cutout tests and the in-process analysis cache."""

import random

import numpy as np
import pytest
import shapely
from shapely.geometry import MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

from oxypanel import geometry as engine
from oxypanel.geometry import (Openings, _blunt_convex, _blunt_convex_all, _disjoint_union, analysis_rules, analyze,
                               dilate, polygons)
from oxypanel.model import Settings
from oxypanel.motif_catalog import SOURCES
from oxypanel.svg import read_svg

PLATE = box(0, 0, 900, 1800)


def jittered_grid(nx=20, ny=40, seed=1):
    rng = random.Random(seed)
    holes = [Point(15 + i * 15.2 + rng.uniform(-2, 2), 15 + j * 15.2 + rng.uniform(-2, 2)).buffer(5 - rng.uniform(0, 3))
             for i in range(nx) for j in range(ny)]
    return box(0, 0, 30 + nx * 15.2, 30 + ny * 15.2).difference(unary_union(holes))


def same_polygons(a, b):
    key = lambda p: shapely.normalize(p).wkb  # noqa: E731
    return sorted(map(key, a)) == sorted(map(key, b))


@pytest.mark.parametrize("radius", [1.5, 4, 10])
def test_grouped_dilation_has_the_vertices_of_the_global_buffer(radius):
    core = jittered_grid().buffer(-radius)
    # 4 mm erodes the 8 mm bridges of the jittered grid into many separate components.
    assert len(polygons(core)) > 1 or radius != 4
    assert same_polygons(dilate(core, radius), polygons(core.buffer(radius)))


def test_a_reduced_precision_fallback_keeps_the_global_buffer():
    # GEOS fails on the eroded frame of this motif at full precision and retries the whole
    # buffer on a 1e-8 mm grid; buffering the other components alone would not.
    core = read_svg(SOURCES / "atelier-ramures.svg", 900, 1800).buffer(-20)
    assert engine._reduced_precision(np.array([core.buffer(20)], dtype=object))
    assert [p.wkb for p in dilate(core, 20)] == [p.wkb for p in polygons(core.buffer(20))]


def test_dilation_of_nothing_is_nothing():
    assert dilate(Polygon(), 4) == []


def test_unions_are_skipped_only_when_nothing_overlaps():
    a, b = box(0, 0, 10, 10), box(10, 0, 20, 10)  # sharing an edge: their interiors do not overlap
    assert _disjoint_union([a, box(30, 0, 40, 10)]).geom_type == "MultiPolygon"
    # Strictly inside another: dropped, the union is the outer one.
    inner = _disjoint_union([box(0, 0, 100, 100), box(10, 10, 20, 20), box(200, 0, 210, 10)])
    assert inner.geom_type == "MultiPolygon" and len(inner.geoms) == 2 and inner.area == 100 * 100 + 100
    # Nested but touching, or overlapping: a real union.
    for shapes in ([box(0, 0, 100, 100), box(0, 0, 10, 10)], [box(0, 0, 10, 10), box(5, 0, 15, 10)]):
        assert _disjoint_union(shapes).equals(unary_union(shapes))
    assert _disjoint_union([a, b], disjoint=True).area == 200


def test_blunt_convex_test_agrees_hole_by_hole():
    rng = random.Random(3)
    holes = [Point(0, 0).buffer(5, quad_segs=rng.randint(1, 4)) for _ in range(20)]
    holes += [Polygon([(0, 0), (10, 0), (5, rng.uniform(1, 30))]) for _ in range(50)]
    holes += [Polygon([(0, 0), (10, 0), (10, 10), (5, 4), (0, 10)]), box(0, 0, 50, 2)]
    expected = [_blunt_convex(hole) for hole in holes]
    assert _blunt_convex_all(holes).tolist() == expected and any(expected) and not all(expected)


def test_one_opening_serves_both_uses_of_a_radius():
    openings = Openings(jittered_grid(5, 5))
    first = openings.opened(4)
    assert openings.opened(4) is first and openings.core(4) is openings.core(4)
    openings.prefetch(10)
    assert same_polygons(openings.opened(10), polygons(openings.core(10).buffer(10)))


def test_a_repeated_analysis_comes_from_the_cache_as_an_independent_copy(monkeypatch):
    engine._analyses.clear()
    calls = []
    real = engine._analyze
    monkeypatch.setattr(engine, "_analyze", lambda *args: calls.append(1) or real(*args))
    shape = PLATE.difference(box(100, 100, 800, 1700)).union(box(444, 100, 456, 500))
    first = analyze(shape, Settings())
    first["findings"].append({"code": "ADDED_BY_CALLER"})
    second = analyze(shape, Settings())
    assert len(calls) == 1 and "ADDED_BY_CALLER" not in [f["code"] for f in second["findings"]]
    # Same geometry, other inputs: other fingerprints.
    analyze(shape, Settings(thickness_mm=4))
    calm = {"schema_version": 1, "wind_pressure_kN_m2": 0.3, "cp_net": 1.0, "load_factor": 1.0,
            "supports": "two_posts", "brackets_per_edge": None, "deflection_ratio": 100.0, "source": "Essai"}
    analyze(shape, Settings(), analysis_rules(Settings(), site=calm))
    assert len(calls) == 3


def test_the_cache_is_bounded(monkeypatch):
    engine._analyses.clear()
    monkeypatch.setattr(engine, "CACHE_SIZE", 2)
    for x in range(4):
        analyze(PLATE.difference(box(100 + x, 100, 200, 200)), Settings())
    assert len(engine._analyses) == 2


def test_the_fingerprint_follows_the_geometry_and_the_material():
    rules = analysis_rules(Settings())
    key = engine.fingerprint(PLATE, Settings(), rules)
    assert key == engine.fingerprint(box(0, 0, 900, 1800), Settings(), rules)
    assert key != engine.fingerprint(MultiPolygon([PLATE]), Settings(), rules)
    assert key != engine.fingerprint(PLATE, Settings(), rules, {"name": "Autre acier"})
