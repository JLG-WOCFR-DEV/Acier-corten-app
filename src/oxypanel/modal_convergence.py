"""Area-weighted comparison of normal buckling modes on two perforated shell surfaces."""

import numpy as np
import shapely

FACTOR_TOLERANCE = 0.05
MIN_MAC = 0.95
# Three degree-two quadrature points per coarse triangle of the displayed S6 surface.
QUADRATURE = np.array([[4, 1, 1], [1, 4, 1], [1, 1, 4]]) / 6


class SurfaceSampler:
    """Linear interpolation on the actual subdivided shell triangles, preserving cutouts."""

    def __init__(self, surface, values):
        self.cells = np.asarray(surface["triangles"])
        self.vertices = np.asarray(surface["points_mm"])[self.cells]
        self.tree = shapely.STRtree(shapely.polygons(self.vertices))
        self.values = np.asarray(values)

    def at(self, points):
        points = np.asarray(points)
        locations = shapely.points(points)
        sources, targets = self.tree.query(locations, predicate="intersects")
        indices, first = np.unique(sources, return_index=True)
        matched = np.empty(len(points), dtype=int)
        matched[indices] = targets[first]
        if len(indices) != len(points):
            missing = np.ones(len(points), dtype=bool)
            missing[indices] = False
            # Nominal boundary nodes may differ by roundoff between refinements.
            nearest = self.tree.nearest(locations[missing])
            if np.any(shapely.distance(locations[missing], self.tree.geometries[nearest]) > 1e-7):
                return None
            matched[missing] = nearest
        a, b, c = self.vertices[matched].transpose(1, 0, 2)
        basis = np.stack((b - a, c - a), axis=-1)
        uv = np.linalg.solve(basis, (points - a)[..., None])[:, :, 0]
        weights = np.column_stack((1 - uv.sum(axis=1), uv))
        return np.einsum("ni,nim->nm", weights, self.values[self.cells[matched]])


def normal_mac(coarse, fine):
    """Compare equal-ranked modes at common physical locations, without filling holes."""
    cells = np.asarray(coarse["triangles"])
    xy = np.asarray(coarse["points_mm"])[cells]
    modes = np.asarray(coarse["normal_modes"]).T
    sampler = SurfaceSampler(fine, np.asarray(fine["normal_modes"]).T)
    cross = np.zeros((3, 3))
    norm_a, norm_b = np.zeros(3), np.zeros(3)
    for start in range(0, len(cells), 4096):
        chunk = slice(start, start + 4096)
        triangles = xy[chunk]
        points = (QUADRATURE @ triangles).reshape(-1, 2)
        v = sampler.at(points)
        if v is None:
            return None
        u = (QUADRATURE @ modes[cells[chunk]]).reshape(-1, 3)
        mass = np.repeat(np.abs(np.linalg.det(triangles[:, 1:] - triangles[:, :1])) / 6, 3)[:, None]
        cross += u.T @ (mass * v)
        norm_a += (mass * u**2).sum(axis=0)
        norm_b += (mass * v**2).sum(axis=0)
    if np.any(norm_a <= 0) or np.any(norm_b <= 0):
        return None
    return np.clip(cross**2 / np.outer(norm_a, norm_b), 0, 1)


def compare_levels(previous, current):
    matrix = normal_mac(previous["display"], current["display"])
    rows = []
    for i, (a, b) in enumerate(zip(previous["factors"][:3], current["factors"][:3], strict=True)):
        change = abs(a - b) / b
        mac = None if matrix is None else float(matrix[i, i])
        # A crossing or an ambiguous equal-ranked pair needs review.
        unique = matrix is not None and mac > max(np.delete(matrix[i], i).max(), np.delete(matrix[:, i], i).max())
        rows.append(
            {"change": change, "mac": mac, "passed": bool(unique and mac >= MIN_MAC and change <= FACTOR_TOLERANCE)}
        )
    return rows
