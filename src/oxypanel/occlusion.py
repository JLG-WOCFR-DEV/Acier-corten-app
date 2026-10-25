"""Part of the view a panel stops, seen square on and from the side.

A sight line crossing the panel at horizontal angle θ from its normal passes only
if it stays in a cut-out through the whole thickness t: entering at x, it leaves
at x + t·tan θ. Each run of metal along a horizontal line therefore also stops the
lines entering up to t·tan θ before it. Runs are exact along each line (the
contours' own crossings), the lines are spaced `step_mm` apart up the panel.
Pure geometry: no light, no viewer distance, no frame or posts.
"""

import math

import numpy as np

from .flatness import _crossings, _edges

ANGLES_DEG = (0, 30, 45, 60)


def occlusion(geometry, width_mm, height_mm, thickness_mm, angles_deg=ANGLES_DEG, step_mm=0.5):
    """{"angles_deg", "occluded", "thickness_mm", "step_mm"}: share of sight lines stopped, per angle.

    `geometry` is one panel in its own frame, x in [0, width_mm], y in [0, height_mm]."""
    lines = max(1, math.ceil(height_mm / step_mm))
    edges = _edges(geometry)
    if len(edges):
        # Lines along x: the crossings take (u, v) = (y, x).
        row, start, end = _crossings(edges[:, [1, 0, 3, 2]], height_mm / lines, lines)
    else:
        row = start = end = np.empty(0)
    start, end = np.clip(start, 0, width_mm), np.clip(end, 0, width_mm)
    first = np.r_[True, row[1:] != row[:-1]] if len(row) else np.empty(0, bool)
    gap = np.where(first, start, start - np.r_[0.0, end[:-1]])
    occluded = []
    for angle in angles_deg:
        shade = thickness_mm * math.tan(math.radians(angle))
        # Runs are sorted along each line and their ends increase: a run's shadow, `shade` wide,
        # reaches at most back to the run just before it, or to the panel's left edge for the first one.
        stopped = (end - start).sum() + np.minimum(gap, shade).sum()
        occluded.append(float(min(1.0, stopped / (lines * width_mm))))
    return {"angles_deg": list(angles_deg), "occluded": occluded, "thickness_mm": thickness_mm, "step_mm": height_mm / lines}
