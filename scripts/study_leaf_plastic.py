"""Experimental elastic-perfectly plastic cycle on the most stressed neck geometry."""

import argparse
import math
import re
from dataclasses import replace
from pathlib import Path

import numpy as np

from compare_leaf_joint import verified_field
from study_leaf_root import ROOT_WINDOW
from oxypanel import stress_convergence
from oxypanel.mechanical_case import MechanicalCase, file_digest, read_json, write_json
from oxypanel.solver_runner import execute
from oxypanel.stability import _vectors

YIELD_MPA = 355.0
PLASTIC_STRAIN_TOLERANCE = 1e-10
POINTS_PER_ELEMENT = 9
PEEQ_HEADER = re.compile(
    r"^\s*equivalent plastic strain \(elem, integ\.pnt\.,pe\)\s*for set PLATE and time\s+(\S+)[ \t]*$",
    re.M,
)


def plastic_deck(elastic):
    section = "*SHELL SECTION,ELSET=PLATE,MATERIAL=STEEL\n"
    stress = "*EL PRINT,ELSET=PLATE,FREQUENCY=999999\nS\n"
    if "*PLASTIC" in elastic or elastic.count(section) != 1 or elastic.count(stress) != 2:
        raise ValueError("Cycle élastique CalculiX avec deux sorties de contraintes requis.")
    return elastic.replace(section, f"*PLASTIC\n{YIELD_MPA:g}, 0\n" + section).replace(
        stress, stress.removesuffix("S\n") + "S, PEEQ\n"
    )


def solve(folder, out, case_path):
    source = folder / "cycle/decharge/panel.inp"
    row = read_json(folder / "result.json")
    if (
        row["fillet_radius_mm"] != 0.75
        or row["neck_width_mm"] != 1.75
        or row["segments_per_quarter"] != 48
        or row["source_run_sha256"] != file_digest(case_path)
        or row["artifacts_sha256"]["decharge/panel.inp"] != file_digest(source)
        or row["mesh_sha256"] != file_digest(folder / "mesh.json")
    ):
        raise ValueError("Cas élastique de référence incompatible.")
    deck = plastic_deck(source.read_text())
    out.mkdir(parents=True, exist_ok=False)
    (out / "panel.inp").write_text(deck)
    case = MechanicalCase.from_dict(read_json(case_path)["case"])
    resources = replace(case.resources, memory_mb=8192, timeout_seconds=1800)
    result = execute(out, "calculix", resources)
    if result["execution_status"] != "completed" or result["image_id"] != row["solver_image_id"]:
        raise ValueError(f"Cycle plastique indisponible : {result.get('reason') or result['execution_status']}")


def read_peeq(text, n_elements):
    fields = {}
    for header in PEEQ_HEADER.finditer(text):
        time = float(header[1])
        if time not in (1, 2) or time in fields:
            raise ValueError("Instant de déformation plastique inattendu.")
        start = header.end()
        while start < len(text) and text[start].isspace():
            start += 1
        end = text.find("\n\n", start)
        values = np.full((n_elements, POINTS_PER_ELEMENT), np.nan)
        for line in text[start : end if end >= 0 else len(text)].splitlines():
            elem, point, value = line.split()
            i, j = int(elem) - 1, int(point) - 1
            if not (0 <= i < n_elements and 0 <= j < POINTS_PER_ELEMENT) or not np.isnan(values[i, j]):
                raise ValueError("Point de Gauss de déformation plastique inconnu ou dupliqué.")
            values[i, j] = float(value)
        if not np.isfinite(values).all() or np.any(values < 0):
            raise ValueError("Champ de déformation plastique incomplet ou invalide.")
        fields[time] = values
    if set(fields) != {1, 2} or np.any(fields[2] + PLASTIC_STRAIN_TOLERANCE < fields[1]):
        raise ValueError("Déformation plastique cumulée incohérente entre charge et décharge.")
    return fields


def evaluate_cycle(mesh, generated, text, *, include_normal=False):
    stress = stress_convergence.extract(text, mesh)
    if stress is None:
        raise ValueError("Contraintes du cycle plastique incomplètes.")
    local = stress_convergence.restrict(stress, ROOT_WINDOW)
    peeq = read_peeq(text, len(mesh["triangles"]))
    loads = read_json(generated / "loads.json")
    nodes = {int(tag): xyz for tag, xyz in read_json(generated / "calculix-nodes.json").items()}
    fixed = set(map(int, loads["calculix_constraints"]))
    displacements = _vectors(text, "displacements", "ALLN", set(nodes))
    reactions = _vectors(text, "forces", "FIXED", fixed)
    if set(displacements) != {1, 2} or set(reactions) != {1, 2}:
        raise ValueError("Déplacements ou réactions manquants.")
    # CalculiX reports applied nodal forces along with the support reactions.
    applied = np.array(loads["applied_force_N"])
    free_load = applied - np.sum([loads["calculix"].get(str(tag), (0, 0, 0)) for tag in fixed], axis=0)
    tolerance = max(1e-6, math.hypot(*applied) * 0.005)
    centers = np.array([[mesh["nodes"][str(tag)][:2] for tag in tri] for tri in mesh["triangles"]]).mean(axis=1)
    phases = {}
    for time, phase in enumerate(stress_convergence.PHASES, 1):
        field = displacements[time]
        peak_node = max(field, key=lambda tag: math.hypot(*field[tag]))
        residual = np.sum(list(reactions[time].values()), axis=0)
        if time == 1:
            residual += free_load
        if math.hypot(*residual) > tolerance:
            raise ValueError("Équilibre des forces non vérifié.")
        plastic_points = peeq[time] > PLASTIC_STRAIN_TOLERANCE
        elements = centers[plastic_points.any(axis=1)]
        peak_index, point = np.unravel_index(peeq[time].argmax(), peeq[time].shape)
        phases[phase] = dict(
            plastic_root_peak_MPa=local["peaks"][phase]["peak_MPa"],
            plastic_panel_peak=stress["peaks"][phase],
            plastic_peak_displacement_mm=math.hypot(*field[peak_node]),
            plastic_peak_displacement_position_mm=nodes[peak_node],
            plastic_peak_displacement_vector_mm=field[peak_node],
            max_peeq=float(peeq[time][peak_index, point]),
            max_peeq_element_center_mm=centers[peak_index].tolist(),
            active_integration_points=int(plastic_points.sum()),
            affected_element_center_bounds_mm=[*elements.min(axis=0), *elements.max(axis=0)] if len(elements) else None,
            force_residual_N=residual.tolist(),
        )
        if include_normal:
            normal_node = max(field, key=lambda tag: abs(field[tag][2]))
            phases[phase].update(
                peak_normal_mm=field[normal_node][2],
                peak_normal_position_mm=nodes[normal_node],
            )
    return math.hypot(*applied), tolerance, phases


def compare_level(reference, folder, plastic, level):
    row, elastic_stress, elastic_local = verified_field(reference, folder, level, 48, 0.75, 1.75)
    run = read_json(plastic / "calculix/run.json")
    deck = folder / "cycle/decharge/panel.inp"
    if (
        run["execution_status"] != "completed"
        or run["image_id"] != row["solver_image_id"]
        or file_digest(deck) != row["artifacts_sha256"]["decharge/panel.inp"]
        or (plastic / "panel.inp").read_text() != plastic_deck(deck.read_text())
        or run["input_sha256"]["panel.inp"] != file_digest(plastic / "panel.inp")
    ):
        raise ValueError("Les cycles comparés doivent partager le même maillage et le même chargement.")
    mesh = read_json(folder / "mesh.json")
    dat = plastic / "calculix/panel.dat"
    weight, tolerance, computed = evaluate_cycle(mesh, folder / "cycle/flambement", dat.read_text())
    phases = {
        phase: dict(
            elastic_root_peak_MPa=elastic_local["peaks"][phase]["peak_MPa"],
            elastic_panel_peak=elastic_stress["peaks"][phase],
            elastic_peak_displacement_mm=row["phases"][phase]["peak_resultant_mm"],
            **result,
        )
        for phase, result in computed.items()
    }
    return dict(
        level=level,
        triangles=row["triangles"],
        applied_self_weight_N=weight,
        force_balance_tolerance_N=tolerance,
        elastic_deck_sha256=file_digest(deck),
        elastic_dat_sha256=row["artifacts_sha256"]["decharge/calculix/panel.dat"],
        plastic_deck_sha256=file_digest(plastic / "panel.inp"),
        plastic_dat_sha256=file_digest(dat),
        mesh_sha256=row["mesh_sha256"],
        phases=phases,
    )


def compare(reference, folders):
    cases = [
        compare_level(reference, elastic, plastic, level)
        for level, (elastic, plastic) in enumerate(zip(folders[::2], folders[1::2], strict=True), 3)
    ]
    return dict(
        qualification="experimental",
        neck_width_mm=1.75,
        fillet_radius_mm=0.75,
        segments_per_quarter=48,
        material_law="elastic_perfectly_plastic",
        assumed_yield_MPa=YIELD_MPA,
        peeq_detection_threshold=PLASTIC_STRAIN_TOLERANCE,
        source_run_sha256=reference["source_run_sha256"],
        solver_image_id=reference["solver_image_id"],
        cases=cases,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("solve")
    run.add_argument("elastic", type=Path)
    run.add_argument("case_path", type=Path)
    run.add_argument("destination", type=Path)
    summary = commands.add_parser("compare")
    summary.add_argument("reference", type=Path)
    summary.add_argument("folders", type=Path, nargs=4, help="Élastique puis plastique pour les niveaux 3 et 4")
    summary.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "solve":
        solve(args.elastic, args.destination, args.case_path)
    else:
        write_json(args.output, compare(read_json(args.reference), args.folders))
