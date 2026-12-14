"""Traverse en tube carré, reliée hors plan aux zones métalliques à mi-hauteur."""
from dataclasses import dataclass
from math import ceil, fsum, isclose
from pathlib import Path

import numpy as np
from shapely import from_wkt
from shapely.geometry import LineString

from oxypanel.units import mass_kg

SIDE_MM = 40
WALL_MM = 3
MIN_ATTACHMENT_WIDTH_MM = 15
MAX_ELEMENT_LENGTH_MM = 40


@dataclass
class Traverse:
    nodes: dict
    elements: list
    ties: dict
    ends: tuple
    loads: dict
    mass_kg: float

    def section_rows(self):
        return [
            "*BEAM SECTION,ELSET=TRAVERSE,MATERIAL=STEEL,SECTION=BOX",
            f"{SIDE_MM}, {SIDE_MM}, {WALL_MM}, {WALL_MM}, {WALL_MM}, {WALL_MM}",
            "0., 1., 0.",
        ]

    def tie_rows(self):
        for tie, weights in self.ties.items():
            terms = [(tie, 1.0), *((node, -w) for node, w in weights.items())]
            yield "*EQUATION"
            yield str(len(terms))
            for start in range(0, len(terms), 4):
                yield ", ".join(f"{node}, 3, {w:.14g}" for node, w in terms[start:start + 4])

    def summary(self):
        return {
            "square_tube_mm": [SIDE_MM, SIDE_MM, WALL_MM],
            "mass_kg": self.mass_kg,
            "location_svg_mm": self.nodes[self.ends[0]][1],
            "attachments_svg_mm": [self.nodes[n][:2] for n in self.ties],
            "end_connections": "encastrées aux deux poteaux",
            "panel_connections": "liaisons ponctuelles de translation normale, sans jeu ni raideur locale",
        }


def make_traverse(case, nodes, elements, geometry: Path, gravity):
    y = case.height_mm / 2
    metal = from_wkt(geometry.read_text())
    section = metal.intersection(LineString([(0, y), (case.width_mm, y)]))
    positions = []
    for segment in getattr(section, "geoms", (section,)):
        if segment.length < MIN_ATTACHMENT_WIDTH_MM:
            continue
        lo, _, hi, _ = segment.bounds
        if lo > 1e-6 and hi < case.width_mm - 1e-6:
            positions.append((lo + hi) / 2)
    if not positions:
        raise ValueError("Aucune zone métallique intérieure à raccorder à la traverse.")
    positions.sort()

    # Interpoler le déplacement sur la coque existante, sans modifier son maillage.
    corners = np.asarray([[nodes[n][:2] for n in element[:3]] for element in elements])
    lower, upper = corners.min(axis=1), corners.max(axis=1)

    def shell_weights(x):
        point = np.array([x, y])
        candidates = np.flatnonzero(np.all((lower - 1e-8 <= point) & (point <= upper + 1e-8), axis=1))
        for i in candidates:
            a, b, c = corners[i]
            l2, l3 = np.linalg.solve(np.column_stack((b - a, c - a)), point - a)
            l1 = 1 - l2 - l3
            if min(l1, l2, l3) >= -1e-9:
                weights = (l1 * (2*l1 - 1), l2 * (2*l2 - 1), l3 * (2*l3 - 1),
                           4*l1*l2, 4*l2*l3, 4*l3*l1)
                return {n: float(w) for n, w in zip(elements[i], weights) if abs(w) > 1e-12}
        raise ValueError(f"Liaison de traverse hors du maillage à x={x:.3f} mm.")

    beam_nodes, beam_elements, ends, ties, loads = {}, [], [], {}, {}
    area = SIDE_MM**2 - (SIDE_MM - 2 * WALL_MM)**2
    density = case.material.density_kg_m3
    z = case.thickness_mm / 2 + SIDE_MM / 2
    first_id = max(nodes) + 1

    def new_node(x):
        node = first_id + len(beam_nodes)
        beam_nodes[node] = [x, y, z]
        return node

    left = new_node(0.)
    ends.append(left)
    for anchor in [*positions, case.width_mm]:
        start = beam_nodes[left][0]
        parts = ceil((anchor - start) / MAX_ELEMENT_LENGTH_MM)
        for i in range(1, parts + 1):
            x = anchor if i == parts else start + i * (anchor - start) / parts
            before = beam_nodes[left][0]
            mid, right = new_node((before + x) / 2), new_node(x)
            beam_elements.append((left, mid, right))
            part_weight = mass_kg(area, x - before, density) * gravity
            for n, fraction in ((left, 1/6), (mid, 2/3), (right, 1/6)):
                loads[n] = loads.get(n, 0.) - fraction * part_weight
            left = right
        if anchor < case.width_mm:
            ties[left] = shell_weights(anchor)
    ends.append(left)
    mass = mass_kg(area, case.width_mm, density)
    if not isclose(-fsum(loads.values()), mass * gravity, rel_tol=1e-10):
        raise ValueError("Poids total de la traverse incohérent.")
    return Traverse(beam_nodes, beam_elements, ties, tuple(ends),
                    {str(n): [0., fy, 0.] for n, fy in loads.items()}, mass)
