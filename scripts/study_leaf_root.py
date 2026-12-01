"""Reproduce the local stress refinement of the 2 mm pilot neck under upright self-weight."""

import argparse
from dataclasses import replace
import math
from pathlib import Path

import numpy as np
from shapely import Polygon, affinity, box, wkt

from oxypanel import stress_convergence
from oxypanel.mechanical import run_case
from oxypanel.svg import read_svg, write_svg
from oxypanel.local_refinement import refine_disk
from oxypanel.mechanical_case import MechanicalCase, file_digest, write_json, Loads, MeshSettings
from oxypanel.mechanical_study import verified_json
from oxypanel.stability import _solve_mesh
from oxypanel.model import InputError

PILOT = Path(__file__).resolve().parents[1] / "benchmarks/claustras-oxymax/feuille-fin.svg"
CENTER = (20, 200)
RADII = (5, 4, 3)
ROOT_WINDOW = box(18, 198, 22, 202)
FILLET_MM = 1.0
ARC_SEGMENTS = 12


def pilot_geometry(fillet, segments=ARC_SEGMENTS, radius=FILLET_MM):
    nominal = read_svg(PILOT, 400, 400)
    if fillet:
        # SVG y increases downward. Add metal between the old corner and a
        # tangent quarter-circle, mirrored on the two banks of the neck.
        for sign in (-1, 1):
            x, y = CENTER[0], CENTER[1] + sign
            arc = [
                (
                    x + radius * (1 - math.cos(i * math.pi / (2 * segments))),
                    y + sign * radius * (1 - math.sin(i * math.pi / (2 * segments))),
                )
                for i in range(segments + 1)
            ]
            nominal = nominal.union(Polygon([(x, y), *arc]))
    return nominal


def create_reference(folder, fillet=False):
    source = PILOT
    if fillet:
        geometry = pilot_geometry(True)
        source = (folder / "feuille-conge.wkt").resolve()
        source.write_text(geometry.wkt)

    case = MechanicalCase(
        "Feuille pilote à col de 2 mm",
        str(source),
        400,
        400,
        3,
        "clamped_bottom",
        Loads(0, gravity_m_s2=(0, -9.80665, 0)),
        mesh=MeshSettings(size_mm=6, local_size_mm=0.5, refine_distance_mm=3, size_source_policy="background_field"),
    )
    write_json(folder / "case.json", case.to_dict())
    result = run_case(folder / "case.json", "calculix", folder / "static")
    if result["execution_status"] != "completed" or result["numerical_status"] != "satisfactory":
        raise InputError(f"Calcul statique initial inutilisable : {result.get('reason') or result['numerical_status']}")
    return folder / "static"


def compare_level(row, field, previous):
    local = stress_convergence.restrict(field, ROOT_WINDOW)
    row["root_peaks"] = local["peaks"]
    if previous is not None:
        row["checks"] = stress_convergence.compare(previous[0], field)
        row["root_checks"] = stress_convergence.compare(previous[1], local)
    return field, local


def finish(summary):
    levels = summary["levels"]
    for key, verdict in [("checks", "convergence"), ("root_checks", "root_convergence")]:
        if all(row.get(key) for row in levels[1:]) and len(levels) == 1 + len(summary["radii_mm"]):
            summary[verdict] = "converged" if all(c["passed"] for c in levels[-1][key].values()) else "not_converged"


def study(source, out, *, fillet=False, refine_fillet=False):
    if refine_fillet and not fillet:
        raise InputError("Le raffinement supplémentaire nécessite le congé de 1 mm.")
    # Circumscribed disk covers the complete fixed 4 mm square.
    radii = (*RADII, math.hypot(2, 2)) if refine_fillet else RADII
    out.mkdir(exist_ok=False, parents=True)
    if source is None:
        source = create_reference(out, fillet)
    run = verified_json(source, "run.json")
    case = MechanicalCase.from_dict(run["case"])
    if (
        run["execution_status"] != "completed"
        or run["numerical_status"] != "satisfactory"
        or case.support != "clamped_bottom"
        or tuple(case.loads.gravity_m_s2) != (0, -9.80665, 0)
        or case.loads.pressure_MPa
        or case.loads.application == "repeated"
    ):
        raise InputError("Un calcul dressé satisfaisant sous poids propre est requis.")
    mesh = verified_json(source, run["artifacts"]["mesh"])
    nominal = wkt.loads((source / "geometry.wkt").read_text())
    if (case.width_mm, case.height_mm, case.thickness_mm) != (400, 400, 3) or not nominal.equals(
        pilot_geometry(fillet)
    ):
        raise InputError("Le maillage doit correspondre au feuillage pilote de 400 × 400 × 3 mm à col de 2 mm.")
    geom = affinity.affine_transform(nominal, [1, 0, 0, -1, 0, case.height_mm])
    rows = []
    summary = dict(
        qualification="experimental",
        panel_mm=[case.width_mm, case.height_mm, case.thickness_mm],
        material=dict(
            E_MPa=case.material.E_MPa, poisson=case.material.poisson, density_kg_m3=case.material.density_kg_m3
        ),
        support=case.support,
        gravity_m_s2=case.loads.gravity_m_s2,
        loaded_relative_tolerance=stress_convergence.RELATIVE,
        unloaded_absolute_tolerance_MPa=stress_convergence.UNLOADED_MPA,
        source_svg_sha256=file_digest(PILOT),
        parent_mesh_sha256=file_digest(source / run["artifacts"]["mesh"]),
        center_mechanical_mm=CENTER,
        radii_mm=radii,
        source_run_sha256=file_digest(source / "run.json"),
        source_geometry_sha256=file_digest(source / "geometry.wkt"),
        imperfection_mm=0.4,
        imperfection_shape="global_quadratic_bow",
        levels=rows,
        root_window_mm=ROOT_WINDOW.bounds,
        root_convergence="not_evaluated",
        convergence="not_evaluated",
    )
    if fillet:
        export = out / "feuille-conge.svg"
        write_svg(export, nominal, 400, 400)
        summary.update(
            modeled_svg_sha256=file_digest(export),
            fillet_radius_mm=FILLET_MM,
            segments_per_quarter=ARC_SEGMENTS,
            max_arc_sagitta_mm=FILLET_MM * (1 - math.cos(math.pi / (4 * ARC_SEGMENTS))),
        )
    previous = None
    for level, radius in enumerate((None, *radii)):
        if radius:
            mesh = refine_disk(mesh, geom, CENTER, radius, case.mesh.max_triangles)
        level_dir = out / f"level-{level}"
        level_dir.mkdir()
        write_json(level_dir / "mesh.json", mesh)
        solve_case = case
        if level > len(RADII):
            solve_case = replace(
                case,
                resources=replace(
                    case.resources,
                    timeout_seconds=max(1200, case.resources.timeout_seconds),
                    memory_mb=max(6144, case.resources.memory_mb),
                ),
            )
        cycle = _solve_mesh(
            solve_case,
            mesh,
            level_dir / "cycle",
            summary["source_run_sha256"],
            file_digest(level_dir / "mesh.json"),
            0.4,
            "global_quadratic_bow",
            modes_only=False,
            include_shapes=False,
            cycle_fields=True,
        )
        if cycle["numerical_status"] != "force_balance_checked" or cycle.get("stress_field") is None:
            raise InputError(f"Contraintes ou équilibre indisponibles au niveau {level}.")
        image = cycle["solver_image_id"]
        if not image or (level and image != summary["solver_image_id"]):
            raise InputError("Image CalculiX inconnue ou différente.")
        summary["solver_image_id"] = image
        field = cycle["stress_field"]
        xyz = np.asarray([[mesh["nodes"][str(n)][:2] for n in tri] for tri in mesh["triangles"]])
        near = np.linalg.norm(xyz.mean(axis=1) - CENTER, axis=1) <= 2
        if not near.any():
            raise InputError("Aucun élément dans le voisinage de mesure de la racine.")
        sizes = np.linalg.norm(xyz - np.roll(xyz, 1, axis=1), axis=2).max(axis=1)[near]
        row = dict(
            level=level,
            triangles=len(xyz),
            near_triangles=len(sizes),
            near_median_max_edge_mm=float(np.median(sizes)),
            minimum_angle_deg=mesh["quality"]["minimum_angle_deg"],
            source_mesh_sha256=cycle["source_mesh_sha256"],
            cycle_dat_sha256=cycle["artifacts_sha256"]["decharge/calculix/panel.dat"],
            cycle_input_sha256=cycle["artifacts_sha256"]["decharge/panel.inp"],
            phases=cycle["phases"],
            stress_peaks=field["peaks"],
        )
        previous = compare_level(row, field, previous)
        rows.append(row)
        print(level, len(xyz), row["stress_peaks"]["loaded"]["peak_MPa"], flush=True)
        write_json(out / "study.json", summary)
    finish(summary)
    write_json(out / "study.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, help="Dossier du dernier calcul statique vérifié du pilote dressé à col de 2 mm"
    )
    parser.add_argument("destination", type=Path)
    parser.add_argument(
        "--fillet", action="store_true", help="Ajouter un congé nominal de 1 mm aux deux angles du raccord."
    )
    parser.add_argument(
        "--refine-fillet",
        action="store_true",
        help="Subdiviser une quatrième fois le maillage sur toute la fenêtre du congé.",
    )
    args = parser.parse_args()
    report = study(args.source, args.destination, fillet=args.fillet, refine_fillet=args.refine_fillet)
    print(f"Convergence à la racine : {report['root_convergence']}")
    raise SystemExit(0 if report["root_convergence"] == report["convergence"] == "converged" else 4)
