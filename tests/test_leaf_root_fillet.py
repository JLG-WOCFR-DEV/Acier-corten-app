from pathlib import Path
import math
import runpy

import pytest
from shapely import LineString, box

from oxypanel.svg import read_svg

pilot = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/study_leaf_root.py"))


def test_tangent_fillets_preserve_the_neck_and_leaf():
    original = pilot["pilot_geometry"](False)
    rounded = pilot["pilot_geometry"](True)
    assert rounded.is_valid and rounded.covers(original)
    added = rounded.difference(original)
    assert len(added.geoms) == 2 and box(20, 198, 21, 202).covers(added)
    assert rounded.intersection(LineString([(22, 198), (22, 202)])).length == pytest.approx(2)
    ideal_area = 2 * (1 - math.pi / 4)
    assert ideal_area < added.area < ideal_area + 0.005
    for patch, cy in zip(sorted(added.geoms, key=lambda p: p.centroid.y), [198, 202], strict=True):
        boundary = list(patch.exterior.coords)[:-1]
        on_arc = [(x, y) for x, y in boundary if math.isclose(math.hypot(x - 21, y - cy), 1, abs_tol=1e-10)]
        assert len(on_arc) == 13
        assert (20, cy) in on_arc and (21, 199 if cy == 198 else 201) in on_arc


def test_exported_pilot_matches_the_solver_geometry():
    geometry = pilot["pilot_geometry"](True)
    path = pilot["PILOT"].with_name("feuille-fin-r1.svg")
    assert read_svg(path, 400, 400).symmetric_difference(geometry).area < 1e-8
