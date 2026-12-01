"""Displacement checks at full self-weight and after unloading to zero."""

import numpy as np

from .modal_convergence import QUADRATURE, SurfaceSampler

ABSOLUTE_MM = 0.02
RELATIVE = 0.05


def compare_phases(coarse, fine, previous, current):
    """Check vector and normal deflection fields at the same physical positions and their peaks."""
    cells = np.asarray(coarse["triangles"])
    xy = np.asarray(coarse["points_mm"])
    values = np.asarray(coarse["values"])
    sampler = SurfaceSampler(fine, fine["values"])
    vector_error = np.zeros(2)
    normal_error = np.zeros(2)
    for start in range(0, len(cells), 4096):
        group = cells[start : start + 4096]
        points = (QUADRATURE @ xy[group]).reshape(-1, 2)
        interpolated = sampler.at(points)
        if interpolated is None:
            return None
        delta = (interpolated - (QUADRATURE @ values[group]).reshape(-1, 6)).reshape(-1, 2, 3)
        vector_error = np.maximum(vector_error, np.linalg.norm(delta, axis=2).max(axis=0))
        normal_error = np.maximum(normal_error, np.abs(delta[:, :, 2]).max(axis=0))
    comparison = {}
    for i, phase in enumerate(("loaded", "unloaded")):
        old, new = previous[phase], current[phase]
        vector = max(float(vector_error[i]), abs(new["peak_resultant_mm"] - old["peak_resultant_mm"]))
        normal = max(float(normal_error[i]), abs(abs(new["peak_normal_mm"]) - abs(old["peak_normal_mm"])))
        # Near zero use the absolute resolution; never divide by an unloading residual.
        relative = RELATIVE if phase == "loaded" else 0
        vector_limit = max(ABSOLUTE_MM, relative * new["peak_resultant_mm"])
        normal_limit = max(ABSOLUTE_MM, relative * abs(new["peak_normal_mm"]))
        comparison[phase] = dict(
            vector_error_mm=vector,
            normal_error_mm=normal,
            vector_limit_mm=vector_limit,
            normal_limit_mm=normal_limit,
            passed=bool(vector <= vector_limit and normal <= normal_limit),
        )
    return comparison
