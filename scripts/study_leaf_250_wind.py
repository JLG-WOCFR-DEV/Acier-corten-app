"""Check yielding of an enlarged neck under the 600 Pa cycle."""

import argparse
from pathlib import Path

from study_leaf_arc import reshape
from study_leaf_plastic import PLASTIC_STRAIN_TOLERANCE
from study_leaf_wide_wind import LEVELS, compare
from study_leaf_wind import run
from oxypanel.mechanical_case import file_digest, read_json, write_json

NECK_WIDTH_MM = 2.5
FILLET_RADIUS_MM = 0.75
ARC_SEGMENTS = 48


def prepare(previous, baseline, source, out, *, neck_width_mm=NECK_WIDTH_MM):
    if any(previous[key] != source[key] for key in ("source_run_sha256", "solver_image_id")):
        raise ValueError("Campagnes de référence incompatibles.")
    if source["fillet_radius_mm"] != 1.0 or source["segments_per_quarter"] != 12:
        raise ValueError("La préparation requiert les maillages de référence R1 à 12 cordes.")
    out.mkdir(parents=True, exist_ok=False)
    levels = []
    for level in LEVELS:
        parent = baseline / f"level-{level}" / "mesh.json"
        if file_digest(parent) != source["levels"][level]["source_mesh_sha256"]:
            raise ValueError(f"Maillage source invalide pour le niveau {level}.")
        mesh = reshape(read_json(parent), ARC_SEGMENTS, FILLET_RADIUS_MM, neck_width_mm)
        mesh_path = out / f"mesh-L{level}.json"
        write_json(mesh_path, mesh)
        levels.append(dict(level=level, triangles=len(mesh["triangles"]), mesh_sha256=file_digest(mesh_path)))
    write_json(
        out / "reference.json",
        dict(
            source_run_sha256=source["source_run_sha256"],
            solver_image_id=source["solver_image_id"],
            neck_width_mm=neck_width_mm,
            fillet_radius_mm=FILLET_RADIUS_MM,
            levels=levels,
        ),
    )


def summarize(previous, reference, case_path, meshes, folders):
    result = compare(previous, reference, case_path, meshes, folders)
    result["peeq_detection_threshold"] = PLASTIC_STRAIN_TOLERANCE
    phases = [phase for case in result["cases"] for phase in case["gravity_and_wind"].values()]
    if any(phase["active_integration_points"] for phase in phases):
        result["plasticity"] = "detected"
    elif len(phases) == 2 * len(LEVELS):
        result["plasticity"] = "below_detection_threshold"
    else:
        result["plasticity"] = "indeterminate"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="Bilan à 600 Pa du col de référence")
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("prepare")
    setup.add_argument("baseline", type=Path, help="Dossier contenant les maillages R1 à 12 cordes")
    setup.add_argument("source", type=Path, help="Bilan JSON des maillages R1 à 12 cordes")
    setup.add_argument("destination", type=Path)
    setup.add_argument("--neck-width", type=float, default=NECK_WIDTH_MM, help="Largeur du nouveau col en mm.")
    job = commands.add_parser("run")
    job.add_argument("mesh_folder", type=Path)
    job.add_argument("case_path", type=Path)
    job.add_argument("destination", type=Path)
    job.add_argument("level", type=int, choices=LEVELS)
    summary = commands.add_parser("compare")
    summary.add_argument("mesh_folder", type=Path)
    summary.add_argument("case_path", type=Path)
    summary.add_argument("folders", nargs=2, type=Path)
    summary.add_argument("output", type=Path)
    args = parser.parse_args()
    previous = read_json(args.previous)
    if args.command == "prepare":
        prepare(previous, args.baseline, read_json(args.source), args.destination, neck_width_mm=args.neck_width)
    else:
        reference = read_json(args.mesh_folder / "reference.json")
        if args.command == "run":
            mesh = args.mesh_folder / f"mesh-L{args.level}.json"
            run(reference, args.case_path, mesh, args.destination, args.level, timeout_seconds=7200, solver_threads=2)
        else:
            meshes = [args.mesh_folder / f"mesh-L{level}.json" for level in LEVELS]
            write_json(args.output, summarize(previous, reference, args.case_path, meshes, args.folders))
