"""A contour that follows the pixels of an image is named once, with the measure of its steps."""

import math

import pytest
from shapely import affinity
from shapely.geometry import Point, Polygon, box

from oxypanel.finding_repair import title
from oxypanel.geometry import analyze
from oxypanel.model import Settings
from oxypanel.verdict import CODES

SETTINGS = Settings(panel_width_mm=400, panel_height_mm=400)


def staircase(size, count, rise=1):
    """A triangular opening whose slanted side is a run of pixel steps."""
    points = [(100, 100)]
    for k in range(count):
        points += [(100 + (k + 1) * size, 100 + k * size * rise), (100 + (k + 1) * size, 100 + (k + 1) * size * rise)]
    return Polygon([*points, (100, 100 + count * size * rise)])


def found(opening):
    result = analyze(box(0, 0, 400, 400).difference(opening), SETTINGS)
    return [f for f in result["findings"] if f["code"] == "STEPPED_CONTOUR"], result


def test_pixel_steps_are_one_warning_with_their_size():
    [finding], result = found(staircase(0.32, 200, rise=2))
    assert finding["severity"] == "warning"
    assert finding["evidence"]["steps"] >= 190
    assert finding["evidence"]["step_mm"] in (pytest.approx(0.32), pytest.approx(0.48), pytest.approx(0.64))
    x, y = finding["position_mm"]
    assert 99 <= x <= 165 and 99 <= y <= 230
    assert "Réimportez l'image" in finding["message"]
    assert "STEPPED_CONTOUR" in CODES["cutting"] and title("STEPPED_CONTOUR") != "STEPPED_CONTOUR"
    # Read first: the steps cause part of the other findings.
    assert len(result["findings"]) > 1 and result["findings"][0] is finding
    # A warning only: the file can still be cut.
    assert result["geometry_status"] == "review_required"


@pytest.mark.parametrize(
    "opening",
    [
        box(100, 100, 200, 200),
        Point(200, 200).buffer(60, quad_segs=64),  # many short segments, but on a curve
        staircase(5, 20),  # a drawn stair motif: steps a person can see
        staircase(0.32, 6),  # a few corners
        affinity.rotate(box(100, 100, 220, 220), 30),
        Polygon([(100 + k * 0.5, 200 + 20 * math.sin(k / 15)) for k in range(300)] + [(250, 300), (100, 300)]),
    ],
    ids=["square", "circle", "stair motif", "few corners", "rotated", "wave"],
)
def test_drawn_contours_are_not_mistaken_for_pixels(opening):
    assert found(opening)[0] == []
