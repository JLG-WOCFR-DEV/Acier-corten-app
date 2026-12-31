"""Compare 1.75 and 2.25 mm necks with the same smoothed fillet and 600 Pa cycle."""

import argparse
from pathlib import Path

from study_leaf_wind import (
    WIND_METRICS,
    mesh_comparisons,
    mesh_convergence_status,
    read_wind_result,
    run,
)
from oxypanel.mechanical_case import read_json, write_json

NECK_WIDTH_MM = 2.25
LEVELS = (3, 4)


def wide_reference(narrow, cross):
    if any(narrow[key] != cross[key] for key in ("source_run_sha256", "solver_image_id")):
        raise ValueError("Campagnes de référence incompatibles.")
    wide = next(
        case
        for case in cross["cases"]
        if case["neck_width_mm"] == NECK_WIDTH_MM and case["fillet_radius_mm"] == narrow["fillet_radius_mm"]
    )
    return {**narrow, "neck_width_mm": NECK_WIDTH_MM, "levels": wide["meshes"]}


def compare(narrow, reference, case_path, meshes, folders):
    cases = []
    for level, mesh, folder in zip(LEVELS, meshes, folders, strict=True):
        narrow_case = next(row for row in narrow["cases"] if row["level"] == level)
        wide_case = read_wind_result(reference, case_path, mesh, folder, level)
        relative_change = {}
        for phase, wide in wide_case["gravity_and_wind"].items():
            baseline = narrow_case["gravity_and_wind"][phase]
            relative_change[phase] = {
                name: (abs(wide[name]) - abs(baseline[name])) / abs(baseline[name]) if baseline[name] else None
                for name in WIND_METRICS
            }
        wide_case.update(
            narrow_case_dat_sha256=narrow_case["dat_sha256"],
            narrow_neck=narrow_case["gravity_and_wind"],
            relative_change_vs_narrow=relative_change,
        )
        cases.append(wide_case)
    comparisons = mesh_comparisons(cases, narrow["mesh_tolerance"])
    return {
        **{
            key: narrow[key]
            for key in (
                "pressure_Pa",
                "pressure_application",
                "load_cycle",
                "fillet_radius_mm",
                "assumed_yield_MPa",
                "solver_image_id",
                "source_run_sha256",
                "mesh_tolerance",
            )
        },
        "neck_width_mm": reference["neck_width_mm"],
        "reference_neck_width_mm": narrow["neck_width_mm"],
        "cases": cases,
        "convergence": mesh_convergence_status(comparisons),
        "mesh_comparisons": comparisons,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("narrow", type=Path)
    parser.add_argument("cross_study", type=Path)
    parser.add_argument("case_path", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    job = commands.add_parser("run")
    job.add_argument("mesh", type=Path)
    job.add_argument("destination", type=Path)
    job.add_argument("level", type=int, choices=LEVELS)
    summary = commands.add_parser("compare")
    summary.add_argument("meshes", nargs=2, type=Path)
    summary.add_argument("folders", nargs=2, type=Path)
    summary.add_argument("output", type=Path)
    args = parser.parse_args()
    narrow = read_json(args.narrow)
    reference = wide_reference(narrow, read_json(args.cross_study))
    if args.command == "run":
        run(reference, args.case_path, args.mesh, args.destination, args.level, timeout_seconds=7200, solver_threads=2)
    else:
        write_json(args.output, compare(narrow, reference, args.case_path, args.meshes, args.folders))
