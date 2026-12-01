"""Refine both plastified corners of the verified worst-case neck mesh."""

import argparse
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from shapely import affinity, transform

from study_leaf_arc import shift_neck_width
from study_leaf_plastic import evaluate_cycle, plastic_deck
from study_leaf_root import pilot_geometry
from oxypanel.local_refinement import refine_disk
from oxypanel.mechanical_case import MechanicalCase, file_digest, read_json, write_json
from oxypanel.solver_runner import execute
from oxypanel.stability import _cycle_deck, write_case_decks

CENTERS_MM = ((20.60, 199.10), (20.60, 200.90))
REFINEMENT_RADII_MM = (0.33, 0.105)
RELATIVE_TOLERANCE = 0.05


def refined_meshes(case, mesh):
    geom = affinity.affine_transform(pilot_geometry(True, 48, 0.75), [1, 0, 0, -1, 0, case.height_mm])
    geom = transform(geom, lambda xy: shift_neck_width(xy, 1.75))
    for level, radius in enumerate(REFINEMENT_RADII_MM, 5):
        for center in CENTERS_MM:
            mesh = refine_disk(mesh, geom, center, radius, case.mesh.max_triangles)
        yield level, mesh


def verified_parent(reference, parent, case_path):
    fine = reference["cases"][-1]
    if (
        fine["level"] != 4
        or file_digest(parent) != fine["mesh_sha256"]
        or file_digest(case_path) != reference["source_run_sha256"]
    ):
        raise ValueError("Le raffinement requiert le maillage fin et le cas source du col défavorable.")
    return MechanicalCase.from_dict(read_json(case_path)["case"]), read_json(parent)


def prepare(reference, parent, case_path, out):
    case, mesh = verified_parent(reference, parent, case_path)
    out.mkdir(parents=True, exist_ok=False)
    for level, mesh in refined_meshes(case, mesh):
        folder = out / f"L{level}"
        generated = folder / "generated"
        folder.mkdir()
        write_json(folder / "mesh.json", mesh)
        (folder / "panel.inp").write_text(build_deck(case, mesh, generated))
        print(f"Niveau {level}, {len(mesh['triangles'])} triangles.", flush=True)


def build_deck(case, mesh, generated):
    write_case_decks(case, mesh, generated)
    template = (generated / "panel.inp").read_text()
    model, static = template.split("*STEP\n*STATIC\n")
    forces = static.split("*NODE PRINT", 1)[0]
    cycle = _cycle_deck(case, model, forces, 0.4, "global_quadratic_bow", {}, True)
    return plastic_deck(cycle)


def solve(reference, case_path, folder, *, timeout_seconds=2400, solver_threads=1):
    case = MechanicalCase.from_dict(read_json(case_path)["case"])
    resources = replace(case.resources, memory_mb=10240, timeout_seconds=timeout_seconds)
    run = execute(folder, "calculix", resources, large_calculix_dat=True, solver_threads=solver_threads)
    if run["execution_status"] != "completed" or run["image_id"] != reference["solver_image_id"]:
        raise ValueError(f"Cycle plastique indisponible : {run.get('reason') or run['execution_status']}")


def local_size(mesh, *, centers_mm=CENTERS_MM):
    points = np.array([[mesh["nodes"][str(tag)][:2] for tag in tri] for tri in mesh["triangles"]])
    distances = np.linalg.norm(points.mean(axis=1)[:, None] - np.array(centers_mm), axis=2)
    selected = points[np.min(distances, axis=1) <= REFINEMENT_RADII_MM[-1]]
    largest_edges = np.linalg.norm(np.roll(selected, 1, axis=1) - selected, axis=2).max(axis=1)
    return float(np.median(largest_edges))


def compare_peaks(previous, current):
    checks = {}
    for key in ("max_peeq", "plastic_root_peak_MPa", "plastic_peak_displacement_mm"):
        before = previous[key]
        after = current[key]
        change = abs(after - before)
        limit = RELATIVE_TOLERANCE * after
        checks[key] = dict(relative_change=change / after if after else None, passed=change <= limit)
    return checks


def compare(reference, parent, case_path, folders):
    case, mesh = verified_parent(reference, parent, case_path)
    fine = reference["cases"][-1]
    rows = [
        dict(
            level=4,
            triangles=fine["triangles"],
            mesh_sha256=fine["mesh_sha256"],
            plastic_dat_sha256=fine["plastic_dat_sha256"],
            local_size_mm=local_size(mesh),
            phases={
                phase: {key: value for key, value in values.items() if not key.startswith("elastic_")}
                for phase, values in fine["phases"].items()
            },
        )
    ]
    for (level, expected), folder in zip(refined_meshes(case, mesh), folders, strict=True):
        actual = read_json(folder / "mesh.json")
        run = read_json(folder / "calculix/run.json")
        deck_hash = file_digest(folder / "panel.inp")
        if (
            actual != expected
            or run["image_id"] != reference["solver_image_id"]
            or run["execution_status"] != "completed"
            or run["input_sha256"]["panel.inp"] != deck_hash
        ):
            raise ValueError(f"Provenance du niveau {level} incompatible.")
        dat = folder / "calculix/panel.dat"
        with TemporaryDirectory() as work:
            generated = Path(work) / "generated"
            if build_deck(case, expected, generated) != (folder / "panel.inp").read_text():
                raise ValueError(f"Le fichier CalculiX ne correspond pas au maillage du niveau {level}.")
            weight, tolerance, phases = evaluate_cycle(actual, generated, dat.read_text())
        rows.append(
            dict(
                level=level,
                triangles=len(actual["triangles"]),
                local_size_mm=local_size(actual),
                mesh_sha256=file_digest(folder / "mesh.json"),
                plastic_deck_sha256=deck_hash,
                plastic_dat_sha256=file_digest(dat),
                applied_self_weight_N=weight,
                balance_tolerance_N=tolerance,
                phases=phases,
                unloaded_comparison=compare_peaks(rows[-1]["phases"]["unloaded"], phases["unloaded"]),
            )
        )
    return dict(
        neck_width_mm=reference["neck_width_mm"],
        fillet_radius_mm=reference["fillet_radius_mm"],
        segments_per_quarter=reference["segments_per_quarter"],
        assumed_yield_MPa=reference["assumed_yield_MPa"],
        solver_image_id=reference["solver_image_id"],
        source_run_sha256=reference["source_run_sha256"],
        centers_mm=CENTERS_MM,
        refinement_radii_mm=REFINEMENT_RADII_MM,
        relative_tolerance=RELATIVE_TOLERANCE,
        levels=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("mesh", type=Path)
    parser.add_argument("case_path", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    prep = actions.add_parser("prepare")
    prep.add_argument("destination", type=Path)
    run = actions.add_parser("solve")
    run.add_argument("level_folder", type=Path)
    summary = actions.add_parser("compare")
    summary.add_argument("level_folders", nargs=2, type=Path)
    summary.add_argument("output", type=Path)
    args = parser.parse_args()
    reference = read_json(args.reference)
    if args.action == "prepare":
        prepare(reference, args.mesh, args.case_path, args.destination)
    elif args.action == "solve":
        verified_parent(reference, args.mesh, args.case_path)
        solve(reference, args.case_path, args.level_folder)
    else:
        write_json(args.output, compare(reference, args.mesh, args.case_path, args.level_folders))
