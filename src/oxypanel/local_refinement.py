"""Conforming midpoint subdivision around a point in the nominal mechanical plane."""

from collections import Counter

import numpy as np
import shapely

from .mesh_diagnostics import check_triangles
from .model import InputError


def refine_disk(mesh, geometry, center, radius, max_triangles):
    if not np.isfinite(radius) or radius <= 0 or np.shape(center) != (2,) or not np.isfinite(center).all():
        raise InputError("Centre et rayon de raffinement invalides.")
    nodes = {int(tag): xyz for tag, xyz in mesh["nodes"].items()}
    cells = mesh["triangles"]
    vertices = np.asarray([[nodes[n][:2] for n in tri] for tri in cells])
    marked = shapely.distance(shapely.polygons(vertices), shapely.Point(center)) <= radius
    if not marked.any():
        raise InputError("La zone de raffinement ne touche aucun élément.")

    def edges(tri):
        return [tuple(sorted((a, b))) for a, b in zip(tri, tri[1:] + tri[:1], strict=True)]

    split = {edge for tri, selected in zip(cells, marked, strict=True) if selected for edge in edges(tri)}
    uses = Counter(edge for tri in cells for edge in edges(tri) if edge in split)
    if len(cells) + sum(uses.values()) > max_triangles:
        raise InputError("Limite de triangles du raffinement local dépassée.")
    groups = {name: set(tags) for name, tags in mesh["groups"].items()}
    midpoint = {}
    next_id = max(nodes) + 1
    for tag, (a, b) in enumerate(sorted(split), next_id):
        midpoint[a, b] = tag
        nodes[tag] = [(x + y) / 2 for x, y in zip(nodes[a], nodes[b], strict=True)]
        if uses[a, b] == 1:
            for group in groups.values():
                if a in group and b in group:
                    group.add(tag)

    triangles = []
    for tri in cells:
        mids = [midpoint.get(edge) for edge in edges(tri)]
        count = sum(m is not None for m in mids)
        if count == 0:
            triangles.append(tri)
        elif count == 3:
            a, b, c = tri
            u, v, w = mids
            triangles.extend([[a, u, w], [u, b, v], [w, v, c], [u, v, w]])
        else:
            # Rotate so the split edge (one midpoint) or unsplit edge (two) is first.
            i = next(i for i, m in enumerate(mids) if (m is None) == (count == 2))
            a, b, c = tri[i:] + tri[:i]
            u, v, w = mids[i:] + mids[:i]
            if count == 1:
                triangles.extend([[a, u, c], [u, b, c]])
            else:
                triangles.extend([[c, w, v], [a, b, v], [a, v, w]])
    quality = check_triangles(nodes, triangles, geometry)
    if not quality["passed_basic_checks"]:
        raise InputError("Échec des contrôles de qualité du maillage raffiné.")
    quality.update(nodes=len(nodes), triangles=len(triangles))
    return dict(
        nodes={str(n): xyz for n, xyz in nodes.items()},
        triangles=triangles,
        groups={k: sorted(v) for k, v in groups.items()},
        fixed_bottom_nodes=sorted(groups["bottom"]),
        coordinates=mesh["coordinates"],
        quality=quality,
    )
