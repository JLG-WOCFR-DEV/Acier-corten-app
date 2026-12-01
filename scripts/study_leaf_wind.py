"""Run the smoothed worst-neck geometry with self-weight and 600 Pa wind."""

import argparse
import re
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from refine_leaf_plastic import CENTERS_MM, local_size, solve
from study_leaf_plastic import evaluate_cycle
from study_leaf_smooth import NECK_WIDTH_MM, build_smooth_deck
from oxypanel.mechanical_case import MechanicalCase, file_digest, read_json, write_json

WIND_PA = 600
WIND_METRICS = ("peak_normal_mm", "plastic_peak_displacement_mm", "max_peeq", "plastic_root_peak_MPa")


def wind_case(case):
    return replace(case, loads=replace(case.loads, pressure_MPa=WIND_PA * 1e-6))


def include_coarse_reference(reference, cross_study):
    if any(reference[key] != cross_study[key] for key in ("source_run_sha256", "solver_image_id")):
        raise ValueError("Campagnes de référence incompatibles.")
    worst = next(
        item
        for item in cross_study["cases"]
        if item["neck_width_mm"] == reference["neck_width_mm"]
        and item["fillet_radius_mm"] == reference["fillet_radius_mm"]
    )
    mesh = next(row for row in worst["meshes"] if row["level"] == 3)
    return {**reference, "levels": [mesh, *reference["levels"]]}


def read_source(reference, case_path, parent, level):
    row = next(item for item in reference["levels"] if item["level"] == level)
    if row["mesh_sha256"] != file_digest(parent) or reference["source_run_sha256"] != file_digest(case_path):
        raise ValueError("Maillage ou calcul source incompatible.")
    return MechanicalCase.from_dict(read_json(case_path)["case"]), read_json(parent), row


def run(reference, case_path, parent, out, level, *, gravity_only=False, timeout_seconds=2400, solver_threads=1):
    case, mesh, _ = read_source(reference, case_path, parent, level)
    out.mkdir(parents=True, exist_ok=False)
    load_case = case if gravity_only else wind_case(case)
    deck, geometry = build_smooth_deck(load_case, mesh, out / "generated", neck_width_mm=reference["neck_width_mm"])
    (out / "panel.inp").write_text(deck)
    write_json(out / "geometry.json", geometry)
    solve(reference, case_path, out, timeout_seconds=timeout_seconds, solver_threads=solver_threads)


def loading_progress(status):
    """Report accepted solver increments, excluding unsuccessful cutbacks."""
    pattern = r"^\s*([12])\s+\d+\s+(\d+U?)\s+\d+\s+(\S+)\s+(\S+)\s+\S+\s*$"
    accepted = {1: 0.0, 2: 0.0}
    cutbacks = {1: 0, 2: 0}
    for step, attempt, _, step_time in re.findall(pattern, status, re.M):
        step = int(step)
        if attempt.endswith("U"):
            cutbacks[step] += 1
        else:
            accepted[step] = max(accepted[step], float(step_time))
    return dict(
        accepted_loading_fraction=accepted[1],
        accepted_unloading_fraction=accepted[2],
        last_accepted_loading_pressure_Pa=WIND_PA * accepted[1],
        loading_cutbacks=cutbacks[1],
        unloading_cutbacks=cutbacks[2],
    )


def coarse_gravity(reference, case_path, parent, folder):
    case, mesh, _ = read_source(reference, case_path, parent, 3)
    solver = read_json(folder / "calculix/run.json")
    deck_hash = file_digest(folder / "panel.inp")
    if (
        solver["image_id"] != reference["solver_image_id"]
        or solver["execution_status"] != "completed"
        or solver["input_sha256"]["panel.inp"] != deck_hash
    ):
        raise ValueError("Cycle de référence du niveau 3 incomplet.")
    with TemporaryDirectory() as work:
        generated = Path(work) / "generated"
        deck, _ = build_smooth_deck(case, mesh, generated)
        if deck != (folder / "panel.inp").read_text():
            raise ValueError("Géométrie de référence du niveau 3 incompatible.")
        nodes = read_json(generated / "calculix-nodes.json")
        mesh["nodes"] = {tag: nodes[tag] for tag in mesh["nodes"]}
        dat = folder / "calculix/panel.dat"
        _, _, phases = evaluate_cycle(mesh, generated, dat.read_text(), include_normal=True)
    return dict(deck_sha256=deck_hash, dat_sha256=file_digest(dat), phases=phases)


def mesh_comparisons(cases, tolerance):
    comparisons = []
    for coarse, fine in zip(cases, cases[1:]):
        phases = {}
        for phase in ("loaded", "unloaded"):
            if phase not in coarse["gravity_and_wind"] or phase not in fine["gravity_and_wind"]:
                continue
            before, after = (case["gravity_and_wind"][phase] for case in (coarse, fine))
            checks = {}
            for metric in WIND_METRICS:
                scale = abs(after[metric])
                delta = abs(after[metric] - before[metric])
                checks[metric] = dict(
                    relative_change=delta / scale if scale else None, passed=delta <= tolerance * scale
                )
            phases[phase] = checks
        comparisons.append(dict(coarse_level=coarse["level"], fine_level=fine["level"], phases=phases))
    return comparisons


def mesh_convergence_status(comparisons):
    finest = comparisons[-1]["phases"]
    if len(finest) != 2:
        return "indeterminate"
    return (
        "converged"
        if all(check["passed"] for phase in finest.values() for check in phase.values())
        else "not_converged"
    )


def read_wind_result(reference, case_path, parent, folder, level):
    case, mesh, baseline = read_source(reference, case_path, parent, level)
    solver = read_json(folder / "calculix/run.json")
    deck_hash = file_digest(folder / "panel.inp")
    if solver["image_id"] != reference["solver_image_id"] or solver["input_sha256"]["panel.inp"] != deck_hash:
        raise ValueError(f"Provenance du cycle sous vent non vérifiée au niveau {level}.")
    status = folder / "calculix/panel.sta"
    if not status.is_file():
        status = folder / "progress.sta"
    if not status.is_file():
        raise ValueError(f"Historique des incréments indisponible au niveau {level}.")
    progress = loading_progress(status.read_text())
    dat = folder / "calculix/panel.dat"
    completed = solver["execution_status"] == "completed"
    phases, tolerance = {}, None
    with TemporaryDirectory() as work:
        generated = Path(work) / "generated"
        deck, geometry = build_smooth_deck(wind_case(case), mesh, generated, neck_width_mm=reference["neck_width_mm"])
        if deck != (folder / "panel.inp").read_text() or ("geometry" in baseline and geometry != baseline["geometry"]):
            raise ValueError("Le cycle sous vent doit reprendre la géométrie lissée de référence.")
        nodes = read_json(generated / "calculix-nodes.json")
        width_shift = (reference["neck_width_mm"] - NECK_WIDTH_MM) / 2
        centers = [(x, y + (width_shift if y > 200 else -width_shift)) for x, y in CENTERS_MM]
        size = baseline.get("nominal_local_size_mm")
        if size is None:
            size = local_size(mesh, centers_mm=centers)
        mesh["nodes"] = {tag: nodes[tag] for tag in mesh["nodes"]}
        loads = read_json(generated / "loads.json")
        if completed:
            _, tolerance, phases = evaluate_cycle(mesh, generated, dat.read_text(), include_normal=True)
    return dict(
        level=level,
        triangles=baseline["triangles"],
        nominal_local_size_mm=size,
        applied_force_N=loads["applied_force_N"],
        force_balance_tolerance_N=tolerance,
        mesh_sha256=file_digest(parent),
        deck_sha256=deck_hash,
        dat_sha256=file_digest(dat) if dat.is_file() else None,
        increments_sha256=file_digest(status),
        solver_execution_status=solver["execution_status"],
        solver_reason=solver.get("reason"),
        wall_seconds=solver["wall_seconds_including_container"],
        timeout_seconds=solver["resources"]["timeout_seconds"],
        solver_threads=solver["solver_threads_requested"],
        progress=progress,
        gravity_and_wind=phases,
    )


def compare(reference, case_path, meshes, folders, gravity_folder):
    gravity = coarse_gravity(reference, case_path, meshes[0], gravity_folder)
    cases = []
    for level, parent, folder in zip((3, 4, 5, 6), meshes, folders, strict=True):
        case = read_wind_result(reference, case_path, parent, folder, level)
        baseline = next(row for row in reference["levels"] if row["level"] == level)
        case["gravity_only"] = baseline.get("phases", gravity["phases"])
        cases.append(case)
    comparisons = mesh_comparisons(cases, reference["relative_tolerance"])
    return dict(
        pressure_Pa=WIND_PA,
        pressure_application="fixed_positive_mechanical_Z_on_metal",
        load_cycle="ramp_self_weight_and_pressure_then_remove_both",
        neck_width_mm=reference["neck_width_mm"],
        fillet_radius_mm=reference["fillet_radius_mm"],
        assumed_yield_MPa=reference["assumed_yield_MPa"],
        solver_image_id=reference["solver_image_id"],
        source_run_sha256=reference["source_run_sha256"],
        mesh_tolerance=reference["relative_tolerance"],
        gravity_level3_deck_sha256=gravity["deck_sha256"],
        gravity_level3_dat_sha256=gravity["dat_sha256"],
        cases=cases,
        convergence=mesh_convergence_status(comparisons),
        mesh_comparisons=comparisons,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("cross_study", type=Path)
    parser.add_argument("case_path", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    job = commands.add_parser("run")
    job.add_argument("mesh", type=Path)
    job.add_argument("destination", type=Path)
    job.add_argument("level", type=int, choices=(3, 4, 5, 6))
    job.add_argument("--gravity-only", action="store_true")
    job.add_argument("--timeout-seconds", type=float, default=2400)
    job.add_argument("--solver-threads", type=int, default=1)
    summary = commands.add_parser("compare")
    summary.add_argument("meshes", nargs=4, type=Path)
    summary.add_argument("folders", nargs=4, type=Path)
    summary.add_argument("gravity_folder", type=Path)
    summary.add_argument("output", type=Path)
    args = parser.parse_args()
    reference = include_coarse_reference(read_json(args.reference), read_json(args.cross_study))
    if args.command == "run":
        run(
            reference,
            args.case_path,
            args.mesh,
            args.destination,
            args.level,
            gravity_only=args.gravity_only,
            timeout_seconds=args.timeout_seconds,
            solver_threads=args.solver_threads,
        )
    else:
        write_json(args.output, compare(reference, args.case_path, args.meshes, args.folders, args.gravity_folder))
