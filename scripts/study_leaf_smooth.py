"""Smooth the two 0.75 mm fillets on the verified plastic benchmark meshes."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from refine_leaf_plastic import build_deck, compare_peaks, solve
from study_leaf_plastic import evaluate_cycle
from oxypanel.mechanical_decks import quadratic_mesh
from oxypanel.mechanical_case import MechanicalCase, file_digest, read_json, write_json

RADIUS_MM = 0.75
NECK_WIDTH_MM = 1.75
ARC_SEGMENTS = 48
TAPER_MM = 0.02


def arc_coordinates(points, sign, neck_width_mm):
    center = (20 + RADIUS_MM, 200 + sign * (neck_width_mm / 2 + RADIUS_MM))
    dx, dy = (points - center).T
    return dx, dy, np.arctan2(-sign * dy, -dx)


def smooth_points(points, neck_width_mm=NECK_WIDTH_MM):
    """Replace the polygon's radial offset with the circular one near each fillet."""
    moved = points.copy()
    pitch = np.pi / (2 * ARC_SEGMENTS)
    for sign in (-1, 1):
        dx, dy, theta = arc_coordinates(points, sign, neck_width_mm)
        midangle = (np.floor(theta / pitch) + 0.5) * pitch
        chord_radius = RADIUS_MM * np.cos(pitch / 2) / np.cos(theta - midangle)
        radius = np.hypot(dx, dy)
        distance = radius - chord_radius
        near = (theta > 0) & (theta < np.pi / 2) & (distance >= -1e-10) & (distance < TAPER_MM)
        scale = (RADIUS_MM - chord_radius[near]) * (1 - np.maximum(0, distance[near]) / TAPER_MM) / radius[near]
        moved[near, 0] += dx[near] * scale
        moved[near, 1] += dy[near] * scale
    return moved


def smooth_deck(deck, moved):
    prefix, rest = deck.split("*NODE,NSET=ALLN\n", 1)
    original, elements = rest.split("*ELEMENT", 1)
    rows = []
    for row in original.splitlines():
        tag, x, y, z = row.split(",")
        if tag in moved:
            x, y = (f" {v:.14g}" for v in moved[tag])
            z = f" {0.4 * (moved[tag][1] / 400) ** 2:.14g}"
        rows.append(f"{tag},{x},{y},{z}")
    return prefix + "*NODE,NSET=ALLN\n" + "\n".join(rows) + "\n*ELEMENT" + elements


def minimum_jacobian_ratio(cells):
    """Bound the planar Jacobian by its six quadratic Bernstein coefficients."""
    r, s = np.array([(0, 0), (1, 0), (0, 1), (0.5, 0), (0.5, 0.5), (0, 0.5)]).T
    base = 1 - r - s
    zeros = np.zeros_like(r)
    dr = np.array([1 - 4 * base, 4 * r - 1, zeros, 4 * (base - r), 4 * s, -4 * s]).T @ cells
    ds = np.array([1 - 4 * base, zeros, 4 * s - 1, -4 * r, 4 * r, 4 * (base - s)]).T @ cells
    determinant = dr[..., 0] * ds[..., 1] - dr[..., 1] * ds[..., 0]
    corners = determinant[:, :3]
    edges = 2 * determinant[:, 3:] - (corners + np.roll(corners, -1, axis=1)) / 2
    ab, ac = (cells[:, i] - cells[:, 0] for i in (1, 2))
    linear = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
    if np.any(linear <= 0):
        raise ValueError("Triangle plan inversé.")
    return float((np.minimum(corners.min(axis=1), edges.min(axis=1)) / linear).min())


def maximum_radial_error(nodes, cells, midpoints, neck_width_mm):
    counts = Counter(tuple(sorted((a, b))) for tri in cells for a, b in zip(tri[:3], tri[1:3] + tri[:1]))
    boundary = np.array([[nodes[a], nodes[b], nodes[midpoints[a, b]]] for (a, b), n in counts.items() if n == 1])
    errors = []
    t = np.linspace(0, 1, 9)
    weights = np.array([(1 - t) * (1 - 2 * t), t * (2 * t - 1), 4 * t * (1 - t)]).T
    for sign in (-1, 1):
        dx, dy, theta = arc_coordinates(boundary[:, :2].reshape(-1, 2), sign, neck_width_mm)
        on_circle = np.abs(np.hypot(dx, dy) - RADIUS_MM) < 1e-10
        on_quarter = (theta >= -1e-10) & (theta <= np.pi / 2 + 1e-10)
        arcs = boundary[(on_circle & on_quarter).reshape(-1, 2).all(axis=1)]
        if not len(arcs):
            raise ValueError("Aucune arête arrondie sur le congé.")
        x, y, _ = arc_coordinates((weights @ arcs).reshape(-1, 2), sign, neck_width_mm)
        errors.append(np.abs(np.hypot(x, y) - RADIUS_MM).max())
    return float(max(errors))


def build_smooth_deck(case, mesh, generated, *, neck_width_mm=NECK_WIDTH_MM):
    deck = build_deck(case, mesh, generated)
    source_nodes, cells, midpoints = quadratic_mesh(
        {int(tag): xyz for tag, xyz in mesh["nodes"].items()}, mesh["triangles"]
    )
    xyz = np.asarray(list(source_nodes.values()))
    xy = xyz[:, :2]
    new_xy = smooth_points(xy, neck_width_mm)
    coordinates = dict(zip(source_nodes, new_xy, strict=True))
    moved = {
        str(tag): point.tolist()
        for tag, old, point in zip(source_nodes, xy, new_xy, strict=True)
        if not np.array_equal(old, point)
    }
    if not moved:
        raise ValueError("Aucun nœud du raccord déplacé.")
    ratio = minimum_jacobian_ratio(np.array([[coordinates[tag] for tag in cell] for cell in cells]))
    error = maximum_radial_error(coordinates, cells, midpoints, neck_width_mm)
    if ratio <= 0 or error >= 1e-6:
        raise ValueError("Arêtes courbes hors tolérance géométrique ou maillage inversé.")
    max_shift = float(np.linalg.norm(new_xy - xy, axis=1).max())
    xyz[:, :2] = new_xy
    write_json(generated / "calculix-nodes.json", dict(zip(source_nodes, xyz.tolist(), strict=True)))
    return smooth_deck(deck, moved), dict(
        moved_nodes=len(moved),
        max_shift_mm=max_shift,
        min_planar_jacobian_ratio=ratio,
        sampled_max_radial_error_mm=error,
    )


def prepare(reference, parent, case_path, out, level):
    row = next(item for item in reference["levels"] if item["level"] == level)
    if row["mesh_sha256"] != file_digest(parent) or reference["source_run_sha256"] != file_digest(case_path):
        raise ValueError("Maillage ou calcul source incompatible.")
    case = MechanicalCase.from_dict(read_json(case_path)["case"])
    mesh = read_json(parent)
    out.mkdir(parents=True, exist_ok=False)
    generated = out / "generated"
    deck, geometry = build_smooth_deck(case, mesh, generated)
    (out / "panel.inp").write_text(deck)
    write_json(
        out / "geometry.json",
        dict(
            level=level, parent_mesh_sha256=file_digest(parent), **geometry, deck_sha256=file_digest(out / "panel.inp")
        ),
    )


def compare(reference, case_path, meshes, folders):
    if reference["source_run_sha256"] != file_digest(case_path):
        raise ValueError("Calcul source incompatible.")
    case = MechanicalCase.from_dict(read_json(case_path)["case"])
    rows = []
    for polygon, parent, folder in zip(reference["levels"], meshes, folders, strict=True):
        mesh_hash = file_digest(parent)
        solver = read_json(folder / "calculix/run.json")
        deck_hash = file_digest(folder / "panel.inp")
        if (
            polygon["mesh_sha256"] != mesh_hash
            or solver["image_id"] != reference["solver_image_id"]
            or solver["execution_status"] != "completed"
            or solver["input_sha256"]["panel.inp"] != deck_hash
        ):
            raise ValueError(f"Provenance du niveau {polygon['level']} incompatible.")
        mesh = read_json(parent)
        dat = folder / "calculix/panel.dat"
        with TemporaryDirectory() as work:
            generated = Path(work) / "generated"
            deck, geometry = build_smooth_deck(case, mesh, generated)
            if deck != (folder / "panel.inp").read_text():
                raise ValueError("Les résultats ne proviennent pas du maillage à arêtes courbes vérifié.")
            moved = read_json(generated / "calculix-nodes.json")
            mesh["nodes"] = {tag: moved[tag] for tag in mesh["nodes"]}
            weight, tolerance, phases = evaluate_cycle(mesh, generated, dat.read_text(), include_normal=True)
        row = dict(
            level=polygon["level"],
            triangles=polygon["triangles"],
            nominal_local_size_mm=polygon["local_size_mm"],
            polygon_unloaded=polygon["phases"]["unloaded"],
            phases=phases,
            geometry=geometry,
            mesh_sha256=mesh_hash,
            deck_sha256=deck_hash,
            dat_sha256=file_digest(dat),
            applied_self_weight_N=weight,
            balance_tolerance_N=tolerance,
        )
        if rows:
            row["unloaded_comparison"] = compare_peaks(rows[-1]["phases"]["unloaded"], phases["unloaded"])
        rows.append(row)
    return dict(
        fillet_radius_mm=RADIUS_MM,
        neck_width_mm=NECK_WIDTH_MM,
        polygon_segments_per_quarter=ARC_SEGMENTS,
        assumed_yield_MPa=reference["assumed_yield_MPa"],
        relative_tolerance=reference["relative_tolerance"],
        load="same_nodal_self_weight_as_polygon",
        taper_mm=TAPER_MM,
        solver_image_id=reference["solver_image_id"],
        source_run_sha256=reference["source_run_sha256"],
        levels=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("case_path", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("mesh", type=Path)
    run.add_argument("destination", type=Path)
    run.add_argument("level", type=int, choices=(4, 5, 6))
    summary = commands.add_parser("compare")
    summary.add_argument("meshes", type=Path, nargs=3)
    summary.add_argument("folders", type=Path, nargs=3)
    summary.add_argument("output", type=Path)
    args = parser.parse_args()
    reference = read_json(args.reference)
    if args.command == "run":
        prepare(reference, args.mesh, args.case_path, args.destination, args.level)
        solve(reference, args.case_path, args.destination)
    else:
        write_json(args.output, compare(reference, args.case_path, args.meshes, args.folders))
