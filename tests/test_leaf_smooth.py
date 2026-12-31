from pathlib import Path
import runpy

import numpy as np
import pytest


@pytest.fixture
def study(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    return runpy.run_path(str(folder / "study_leaf_smooth.py"))


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("neck_width", [1.75, 2.25, 2.5, 3.0, 3.5])
def test_projection_puts_chord_points_on_circle(study, sign, neck_width):
    center = np.array([20.75, 200 + sign * (neck_width / 2 + 0.75)])
    pitch = np.pi / 96
    ends = center + 0.75 * np.array([[-1, 0], [-np.cos(pitch), -sign * np.sin(pitch)]])
    middle = ends.mean(axis=0)
    interior = center + 1.05 * (middle - center)
    points = np.vstack((ends, middle, interior))
    moved = study["smooth_points"](points, neck_width)
    assert np.linalg.norm(moved[:3] - center, axis=1) == pytest.approx([0.75] * 3, abs=1e-12)
    np.testing.assert_array_equal(moved[[0, 1, 3]], points[[0, 1, 3]])
    assert np.linalg.norm(moved[2] - points[2]) > 0


def test_jacobian_detects_an_inverted_quadratic_edge(study):
    triangle = np.array([[[0.0, 0], [1, 0], [0, 1], [0.5, 0], [0.5, 0.5], [0, 0.5]]])
    check = study["minimum_jacobian_ratio"]
    assert check(triangle) == pytest.approx(1.0)
    triangle[0, 3, 0] = 1.0
    assert check(triangle) < 0
