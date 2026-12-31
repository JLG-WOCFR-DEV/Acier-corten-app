"""Put a traced contour back on the middle of the pixel edge it follows.

The tracer keeps the outer corner of every pixel step. Straight edges are exact, but each slanted or curved
one sits up to half a pixel outside its shape: openings grow and the metal between them gets thinner. Here
every side is fitted to the pixel edges it stands for, and every vertex goes where its two sides meet.
"""

import re

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LinearRing, MultiPolygon, Polygon
from shapely.geometry.polygon import orient

from .geometry import polygons

# A vertex moves by the half pixel it was off, not to another place of the drawing.
MAX_SHIFT_PX = 1.5
# Pull towards the traced vertex, felt only along two nearly aligned sides.
ANCHOR = 0.02
# Crossings undone one place at a time; a drawing with more of them keeps its trace.
MAX_REPAIRS = 400
# On a finer grid, in image pixels: no step left, for a grey picture as for a black and white one.
RESPACING_PX = 0.75


def _successors(metal):
    """Unit pixel edges with the metal on the right hand on screen: {corner: [next corner, ...]}."""
    padded = np.pad(metal, 1)
    here, stride = padded[1:-1, 1:-1], metal.shape[1] + 1
    starts, ends = [], []
    for other, start, end in (
        (padded[:-2, 1:-1], (0, 0), (1, 0)),
        (padded[1:-1, 2:], (1, 0), (1, 1)),
        (padded[2:, 1:-1], (1, 1), (0, 1)),
        (padded[1:-1, :-2], (0, 1), (0, 0)),
    ):
        y, x = np.nonzero(here & ~other)
        starts.append((y + start[1]) * stride + x + start[0])
        ends.append((y + end[1]) * stride + x + end[0])
    chain = {}
    for start, end in zip(np.concatenate(starts).tolist(), np.concatenate(ends).tolist()):
        chain.setdefault(start, []).append(end)
    return chain, stride


def _walk(chain, corners):
    """Pixel corners from each vertex to the next, or None when the ring does not follow the pixel edges."""
    sides, passed = [], set()
    for start, end in zip(corners, corners[1:] + corners[:1]):
        path = [start]
        while path[-1] != end or len(path) == 1:
            following = chain.get(path[-1])
            # Two pixels meeting by a corner leave two ways on, and a ring goes round once: else it keeps its trace.
            if following is None or len(following) != 1 or path[-1] in passed:
                return None
            passed.add(path[-1])
            path.append(following[0])
        sides.append(path)
    return sides


def _sides(points, chain, stride):
    """The pixel corners behind each side of a ring, or None when it does not follow the pixel edges."""
    grid = np.rint(points)
    if np.abs(points - grid).max() > 1e-3:
        return None
    return _walk(chain, (grid[:, 1] * stride + grid[:, 0]).astype(int).tolist())


def _center_ring(points, chain, stride):
    grid, sides = np.rint(points), _sides(points, chain, stride)
    if sides is None:
        return points
    normals, centers = np.empty_like(grid), np.empty_like(grid)
    for i, side in enumerate(sides):
        corner = np.asarray(side)
        xy = np.column_stack((corner % stride, corner // stride)).astype(float)
        middle = (xy[1:] + xy[:-1]) / 2
        centers[i] = middle.mean(axis=0)
        offset = middle - centers[i]
        if len(middle) > 2:
            _, axes = np.linalg.eigh(offset.T @ offset)
            normals[i] = axes[:, 0]
        else:
            chord = xy[-1] - xy[0]
            normals[i] = np.array([-chord[1], chord[0]]) / np.hypot(*chord)
    before, center_before = np.roll(normals, 1, axis=0), np.roll(centers, 1, axis=0)
    # Least squares distance to both sides, anchored to the traced vertex.
    matrix = normals[:, :, None] * normals[:, None, :] + before[:, :, None] * before[:, None, :]
    matrix += ANCHOR * np.eye(2)
    wanted = normals * (normals * (centers - grid)).sum(axis=1, keepdims=True)
    wanted += before * (before * (center_before - grid)).sum(axis=1, keepdims=True)
    shift = np.linalg.solve(matrix, wanted[:, :, None])[:, :, 0]
    shift[np.hypot(*shift.T) > MAX_SHIFT_PX] = 0
    return grid + shift


def _respaced(points, chain, stride, tolerance):
    """Vertices chosen again along the same pixel edges, from the middle of each: there a step hardly shows."""
    sides = _sides(points, chain, stride)
    if sides is None:
        return points
    corner = np.asarray([place for side in sides for place in side[:-1]])
    xy = np.column_stack((corner % stride, corner // stride)).astype(float)
    middle = (xy + np.roll(xy, -1, axis=0)) / 2
    kept = shapely.get_coordinates(LinearRing(middle).simplify(tolerance))[:-1]
    index = {tuple(place): i for i, place in enumerate(middle.tolist())}
    chosen = xy[sorted(index[tuple(place)] for place in kept.tolist())]
    return chosen if len(chosen) > 2 else points


def _untangle(traced, moved):
    """Give their traced place back to the few vertices whose move makes two sides cross; count them."""
    kept = [np.zeros(len(points), bool) for points in traced]

    def shape():
        rings = [np.where(k[:, None], t, m) for t, m, k in zip(traced, moved, kept)]
        return Polygon(rings[0], rings[1:])

    current = shape()
    for _ in range(MAX_REPAIRS):
        if current.is_valid:
            return current, kept
        place = re.search(r"\[(\S+) (\S+)\]", shapely.is_valid_reason(current))
        if place is None:
            break
        spot = np.array([float(place[1]), float(place[2])])
        reach, before = 2.0, sum(int(k.sum()) for k in kept)
        # At least one more vertex each time, so this ends.
        while sum(int(k.sum()) for k in kept) == before and reach < 1e5:
            for k, t in zip(kept, traced):
                k |= np.hypot(*(t - spot).T) <= reach
            reach *= 2
        current = shape()
    for k in kept:
        k[:] = True
    return shape(), kept


def center(geometry, metal, scale=1):
    """Centred copy of a traced drawing (image pixels), and what it took.
    `metal` is on a grid `scale` times finer."""
    chain, stride = _successors(metal)
    height, width = metal.shape
    shapes, count, still, largest = [], 0, 0, 0.0
    for part in polygons(geometry):
        part = orient(part, 1.0)
        traced = [np.asarray(ring.coords)[:-1, :2] * scale for ring in (part.exterior, *part.interiors)]
        if scale > 1:
            # The tracer only takes out steps of one unit: those of the image are larger there.
            traced = [_respaced(points, chain, stride, RESPACING_PX * scale) for points in traced]
        moved = [np.clip(_center_ring(points, chain, stride), 0, (width, height)) for points in traced]
        shape, kept = _untangle(traced, moved)
        for t, m, k in zip(traced, moved, kept):
            shift = np.hypot(*(m - t).T)
            count += len(t)
            still += int((k & (shift > 0)).sum())
            largest = max(largest, float(shift[~k].max(initial=0)))
        shapes.append(shape)
    centred = MultiPolygon(shapes) if len(shapes) != 1 else shapes[0]
    if not centred.is_valid:
        return geometry, {"version": 1, "vertices": count, "vertices_kept": count, "max_shift_px": 0.0}
    return (
        affinity.scale(centred, 1 / scale, 1 / scale, origin=(0, 0)),
        {"version": 1, "vertices": count, "vertices_kept": still, "max_shift_px": largest / scale},
    )
