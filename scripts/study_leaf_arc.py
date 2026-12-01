"""Compare fillet chord counts with identical connectivity on a selected R1 mesh."""

import argparse
from dataclasses import replace
import math
from pathlib import Path

import numpy as np
from shapely import affinity, transform

from study_leaf_root import ARC_SEGMENTS, ROOT_WINDOW, pilot_geometry
from oxypanel.mechanical_case import MechanicalCase, file_digest, read_json, write_json
from oxypanel.mesh_diagnostics import check_triangles
from oxypanel.stability import _solve_mesh
from oxypanel import stress_convergence


def reshape_nodes(coordinates, segments):
    if segments not in (24, 48):
        raise ValueError("Le banc compare 24 et 48 cordes au contour à 12 cordes.")
    nodes = {int(k): list(v) for k, v in coordinates.items()}
    xy = np.array([v[:2] for v in nodes.values()])
    ids = list(nodes)
    for cy, sign in ((198, 1), (202, -1)):

        def arc(t):
            return np.array([21 - np.cos(t), cy + sign * np.sin(t)])

        angles = np.linspace(0, math.pi / 2, ARC_SEGMENTS + 1)
        for start, end in zip(angles[:-1], angles[1:], strict=True):
            a, b = arc(start), arc(end)
            delta = b - a
            t = ((xy - a) @ delta) / (delta @ delta)
            on = np.linalg.norm(xy - a - t[:, None] * delta, axis=1) < 1e-10
            for i in np.flatnonzero(on & (t > 1e-9) & (t < 1 - 1e-9)):
                subdivisions = segments // ARC_SEGMENTS
                pos = t[i] * subdivisions
                k = math.floor(pos)
                step = (end - start) / subdivisions
                left, right = arc(start + step * k), arc(start + step * (k + 1))
                nodes[ids[i]][:2] = left + (pos - k) * (right - left)
    return nodes


def adjust_radius(nodes, radius):
    # Scale both quarter arcs about the original sharp corners. Taper the
    # displacement to zero within 4 mm to keep the surrounding mesh intact.
    if not 0.75 <= radius <= 1.25:
        raise ValueError("Le banc de sensibilité couvre les rayons de 0,75 à 1,25 mm.")
    for xyz in nodes.values():
        x, y = xyz[:2]
        dx, dy = x - 20, abs(y - 200) - 1
        if abs(dx) >= 4 or dy >= 4:
            continue
        wx = min(1, (4 - abs(dx)) / 3)
        wy = min(1, (4 - dy) / 3)
        xyz[0] += (radius - 1) * min(1, max(0, dx)) * wx * wy
        xyz[1] += math.copysign(1, y - 200) * (radius - 1) * min(1, max(0, dy)) * wx * wy


def shift_neck_width(xy, neck_width):
    """Move the two banks symmetrically, including the tangent fillets."""
    if not 1.75 <= neck_width <= 2.25:
        raise ValueError("Le banc de sensibilité couvre les largeurs de col de 1,75 à 2,25 mm.")
    result = xy.copy()
    x = xy[:, 0]
    offset = xy[:, 1] - 200
    distance = np.abs(offset)
    # Full displacement through the fillets and along the 30 mm stem.
    along = np.clip(np.minimum(x - 16, 54 - x) / 4, 0, 1)
    across = np.clip(np.minimum(distance, (10 - distance) / 7.5), 0, 1)
    result[:, 1] += (neck_width - 2) / 2 * np.sign(offset) * along * across
    return result


def reshape(mesh, segments, radius=1.0, neck_width=2.0):
    nodes = reshape_nodes(mesh["nodes"], segments)
    if radius != 1:
        adjust_radius(nodes, radius)
    geom = affinity.affine_transform(pilot_geometry(True, segments, radius), [1, 0, 0, -1, 0, 400])
    if neck_width != 2:
        moved = shift_neck_width(np.array(list(nodes.values()))[:, :2], neck_width)
        for xyz, xy in zip(nodes.values(), moved, strict=True):
            xyz[:2] = xy.tolist()
        geom = transform(geom, lambda xy: shift_neck_width(xy, neck_width))
    quality = check_triangles(nodes, mesh["triangles"], geom)
    if not quality["passed_basic_checks"]:
        raise ValueError("Maillage du congé invalide.")
    return {**mesh, "nodes": {str(k): v for k, v in nodes.items()}, "quality": {**mesh["quality"], **quality}}


def study(baseline, case_path, out, segments, level=4, radius=1.0, neck_width=2.0):
    if level not in (3, 4):
        raise ValueError("Le banc utilise les niveaux 3 et 4.")
    reference = read_json(baseline / "study.json")
    if (
        reference.get("segments_per_quarter") != ARC_SEGMENTS
        or reference.get("fillet_radius_mm") != 1
        or len(reference["levels"]) != 5
    ):
        raise ValueError("Le banc exige les cinq maillages de référence du congé R1 à 12 cordes.")
    parent = baseline / f"level-{level}" / "mesh.json"
    if (
        file_digest(parent) != reference["levels"][level]["source_mesh_sha256"]
        or file_digest(case_path) != reference["source_run_sha256"]
    ):
        raise ValueError("Le maillage et le calcul source doivent correspondre à l’étude de référence.")
    mesh = reshape(read_json(parent), segments, radius, neck_width)
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "mesh.json", mesh)
    case = MechanicalCase.from_dict(read_json(case_path)["case"])
    case = replace(case, resources=replace(case.resources, memory_mb=6144, timeout_seconds=1800))
    cycle = _solve_mesh(
        case,
        mesh,
        out / "cycle",
        file_digest(case_path),
        file_digest(out / "mesh.json"),
        0.4,
        "global_quadratic_bow",
        modes_only=False,
        include_shapes=False,
        cycle_fields=True,
    )
    if cycle["numerical_status"] != "force_balance_checked" or cycle["solver_image_id"] != reference["solver_image_id"]:
        raise ValueError("Équilibre ou version du solveur non vérifiés.")
    local = stress_convergence.restrict(cycle["stress_field"], ROOT_WINDOW)
    write_json(
        out / "result.json",
        dict(
            fillet_radius_mm=radius,
            neck_width_mm=neck_width,
            segments_per_quarter=segments,
            root_peaks=local["peaks"],
            panel_peaks=cycle["stress_field"]["peaks"],
            triangles=len(mesh["triangles"]),
            minimum_angle_deg=mesh["quality"]["minimum_angle_deg"],
            source_run_sha256=file_digest(case_path),
            parent_mesh_sha256=file_digest(parent),
            mesh_sha256=file_digest(out / "mesh.json"),
            artifacts_sha256=cycle["artifacts_sha256"],
            solver_image_id=cycle["solver_image_id"],
            phases=cycle["phases"],
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("case_path", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("segments", type=int, choices=(24, 48))
    parser.add_argument("--level", type=int, choices=(3, 4), default=4)
    parser.add_argument("--radius", type=float, default=1.0, help="Rayon du congé en mm (0,75 à 1,25).")
    parser.add_argument("--neck-width", type=float, default=2.0, help="Largeur du col en mm (1,75 à 2,25).")
    args = parser.parse_args()
    study(args.baseline, args.case_path, args.destination, args.segments, args.level, args.radius, args.neck_width)
