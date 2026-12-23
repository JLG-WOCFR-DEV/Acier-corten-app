import math

import shapely
from shapely.geometry import Polygon, box

from oxypanel.geometry import Openings, _reduced_precision, _steady


def test_the_metal_is_read_again_when_geos_erodes_it_on_a_coarse_grid():
    """Seen on a drawing of 13 588 points: 79 false tongues appeared once a correction had been applied."""
    hole = Polygon([(50 + 20*math.cos(k/7), 40 + 15*math.sin(k/7)) for k in range(44)])
    plate = box(1/3, 1/7, 100, 80).difference(hole)
    parts, openings = [plate], Openings(plate)
    assert _steady(parts, openings, 4) == (parts, openings)
    coarse = Openings(plate)
    coarse._once(("core", 4), lambda: shapely.set_precision(plate.buffer(-4), .1))
    again, steady = _steady(parts, coarse, 4)
    assert steady is not coarse and not _reduced_precision([steady.core(4)])
    assert again[0].hausdorff_distance(plate) < 1e-5
