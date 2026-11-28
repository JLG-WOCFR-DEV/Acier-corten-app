"""Comparer le poids propre debout entre deux poteaux rigides dans CalculiX."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from math import fsum, hypot, isclose, pi, sin, sqrt
from pathlib import Path
import sys

from oxypanel.mechanical_case import MechanicalCase, file_digest, write_json
from oxypanel.mechanical_decks import nodal_tractions, quadratic_mesh
from oxypanel.mechanical_results import calculix_dat
from oxypanel.mechanical_study import verified_json
from oxypanel.solver_runner import execute
from oxypanel.stability import _vectors
from oxypanel.units import mass_kg

from traverse import make_traverse

FORMATS = ("europe", "usa")
GRAVITY = 9.80665
INITIAL_BOW_MM = 0.4


def side_groups(nodes, width, height):
    tolerance = max(width, height) * 1e-9
    groups = {
        "LEFT": {n for n, p in nodes.items() if abs(p[0]) < tolerance},
        "RIGHT": {n for n, p in nodes.items() if abs(p[0] - width) < tolerance},
    }
    for side in groups.values():
        extents = (min(nodes[n][1] for n in side), max(nodes[n][1] for n in side))
        if abs(extents[0]) > tolerance or abs(extents[1] - height) > tolerance:
            raise ValueError("L’appui latéral ne couvre pas la hauteur.")
    return groups


def write_deck(path, case, nodes, elements, groups, loads, bow_mm, *, stress, traverse=None):
    rows = ["*HEADING", "Bambou debout - poids propre - encastrements lateraux", "*NODE,NSET=ALLN"]
    for n, (x, y, _) in nodes.items():
        z = bow_mm * sin(pi * x / case.width_mm) ** 2 * sin(pi * y / case.height_mm)
        rows.append(f"{n}, {x:.14g}, {y:.14g}, {z:.14g}")
    if traverse:
        rows.extend(f"{n}, {x:.14g}, {y:.14g}, {z:.14g}" for n, (x, y, z) in traverse.nodes.items())
    rows.append("*ELEMENT,TYPE=S6,ELSET=PLATE")
    rows.extend(f"{i}, " + ", ".join(map(str, e)) for i, e in enumerate(elements, 1))
    if traverse:
        rows.append("*ELEMENT,TYPE=B32R,ELSET=TRAVERSE")
        rows.extend(f"{i}, " + ", ".join(map(str, e))
                    for i, e in enumerate(traverse.elements, len(elements) + 1))
    for name, side in groups.items():
        identifiers = sorted(side)
        rows.append(f"*NSET,NSET={name}")
        rows.extend(", ".join(map(str, identifiers[i:i+12])) for i in range(0, len(identifiers), 12))
    rows.extend(("*MATERIAL,NAME=STEEL", "*ELASTIC", f"{case.material.E_MPa}, {case.material.poisson}",
                 "*SHELL SECTION,ELSET=PLATE,MATERIAL=STEEL", str(case.thickness_mm)))
    if traverse:
        rows.extend(traverse.section_rows())
        rows.extend(traverse.tie_rows())
    rows.extend(("*BOUNDARY", "LEFT, 1, 6", "RIGHT, 1, 6",
                 "*STEP,NLGEOM,INC=100" if stress else "*STEP,NLGEOM,INC=50" if bow_mm else "*STEP", "*STATIC"))
    if bow_mm or stress:
        if case.loads.pressure_MPa <= 0.00015:
            increment = "0.5, 1., 1.e-5, 0.5"
        elif case.thickness_mm >= 4:
            increment = "0.25, 1., 1.e-5, 0.25"
        else:
            increment = "0.1, 1., 1.e-5, 0.2"
        rows.append(increment)
    rows.append("*CLOAD")
    rows.extend(f"{n}, {i}, {value:.14g}" for n, force in loads.items()
                for i, value in enumerate(force, 1) if value)
    rows.extend(("*NODE PRINT,NSET=ALLN,FREQUENCY=999999", "U",
                 "*NODE PRINT,NSET=LEFT,FREQUENCY=999999", "RF",
                 "*NODE PRINT,NSET=RIGHT,FREQUENCY=999999", "RF"))
    if stress:
        rows.extend(("*EL PRINT,ELSET=PLATE,FREQUENCY=999999", "S"))
    rows.append("*END STEP")
    path.write_text("\n".join(rows) + "\n")


def calculate(prior, output, bow_mm, *, pressure_pa=0.0, thickness_mm=None, with_traverse=False):
    previous = verified_json(prior, "run.json")
    mesh = verified_json(prior, previous["artifacts"]["mesh"])
    if not mesh["quality"]["passed_basic_checks"] or mesh.get("coordinates") != "mechanical_y_up":
        raise ValueError("Maillage antérieur non vérifié.")
    case = MechanicalCase.from_dict(previous["case"])
    if thickness_mm is not None:
        case = replace(case, thickness_mm=thickness_mm)
    case = replace(case, loads=replace(case.loads, pressure_MPa=pressure_pa / 1_000_000,
                                       gravity_m_s2=(0, -GRAVITY, 0)))
    initial = {int(n): coords for n, coords in mesh["nodes"].items()}
    nodes, elements, _ = quadratic_mesh(initial, mesh["triangles"])
    groups = side_groups(nodes, case.width_mm, case.height_mm)
    loads = nodal_tractions(nodes, elements, case.surface_traction(), quadratic=True)
    mass = mass_kg(mesh["quality"]["geometry_area_mm2"], case.thickness_mm, case.material.density_kg_m3)
    weight = mass * GRAVITY
    if not isclose(-sum(f[1] for f in loads.values()), weight, rel_tol=1e-7):
        raise ValueError("Le poids intégré diffère du poids maillé.")
    wind = mesh["quality"]["geometry_area_mm2"] * case.loads.pressure_MPa
    if not isclose(fsum(f[2] for f in loads.values()), wind, rel_tol=1e-7):
        raise ValueError("La force de vent intégrée diffère de la traction surfacique.")
    traverse = None
    if with_traverse:
        geometry = prior / "geometry.wkt"
        traverse = make_traverse(case, nodes, elements, geometry, GRAVITY)
        loads.update(traverse.loads)
        for side, end in zip(("LEFT", "RIGHT"), traverse.ends):
            groups[side].add(end)
        weight += traverse.mass_kg * GRAVITY
    output.mkdir(parents=True)
    deck = output / "panel.inp"
    stress = pressure_pa != 0.0
    write_deck(deck, case, nodes, elements, groups, loads, bow_mm, stress=stress, traverse=traverse)
    resources = replace(case.resources, timeout_seconds=900) if stress else case.resources
    run = execute(output, "calculix", resources, solver_threads=2)
    summary = {
        "execution_status": run["execution_status"],
        "numerical_status": "not_evaluated",
        "solver_image": run.get("image_id"),
        "reason": run.get("reason"),
        "total_solver_seconds": run.get("wall_seconds_including_container"),
        "source_sha256": previous["source_sha256"],
        "solver_input_sha256": file_digest(deck),
        "source_mesh_sha256": file_digest(prior / previous["artifacts"]["mesh"]),
        "width_height_mm": [case.width_mm, case.height_mm],
        "thickness_mm": case.thickness_mm,
        "material": case.material.to_dict(),
        "support": "Deux encastrements continus le long des bords verticaux",
        "gravity_m_s2": [0, -GRAVITY, 0],
        "imperfection_mm": bow_mm,
        "triangles": len(elements),
        "mesh_size_mm": case.mesh.size_mm,
        "side_nodes": {name: len(side) for name, side in groups.items()},
        "mass_kg": mass + (traverse.mass_kg if traverse else 0),
        "weight_N": weight,
        "pressure_Pa": pressure_pa,
        "wind_N": wind,
    }
    if traverse:
        summary["traverse"] = traverse.summary()
        summary["panel_mass_kg"] = mass
    if run["execution_status"] == "completed":
        field_path = output / "calculix/panel.dat"
        text = field_path.read_text()
        field_nodes = set(nodes)
        if traverse:
            field_nodes.update(traverse.nodes)
        displacement = _vectors(text, "displacements", "ALLN", field_nodes)[1.0]
        reactions = {}
        for name, side in groups.items():
            forces = _vectors(text, "forces", name, side)[1.0]
            reactions[name] = [sum(forces[n][i] - loads.get(str(n), [0, 0, 0])[i] for n in side)
                               for i in range(3)]
        applied = (0.0, -weight, wind)
        residual = [sum(r[i] for r in reactions.values()) + applied[i] for i in range(3)]
        error = hypot(*residual) / hypot(*applied)
        in_plane = max(nodes, key=lambda n: hypot(*displacement[n][:2]))
        normal = max(nodes, key=lambda n: abs(displacement[n][2]))
        ux, uy, _ = displacement[in_plane]
        summary.update(
            numerical_status="force_balance_checked" if error <= 0.005 else "insufficient",
            side_reactions_N=reactions,
            force_residual_N=residual,
            force_residual_relative=error,
            in_plane_mm=hypot(ux, uy),
            in_plane_components_mm=[ux, uy],
            in_plane_location_svg_mm=[nodes[in_plane][0], case.height_mm - nodes[in_plane][1]],
            normal_mm=displacement[normal][2],
            normal_location_svg_mm=[nodes[normal][0], case.height_mm - nodes[normal][1]],
            solver_output_sha256=file_digest(field_path),
        )
        if traverse:
            summary["traverse"].update(
                max_out_of_plane_mm=max(abs(displacement[n][2]) for n in traverse.nodes),
                link_residual_mm=max(abs(displacement[n][2] - fsum(w * displacement[j][2] for j, w in ties.items()))
                                     for n, ties in traverse.ties.items()),
            )
        if stress:
            # Extract the separately validated Gaussian stress field. Two support
            # sets are disjoint and their union is the expected RF node set.
            _, _, stresses = calculix_dat(field_path, field_nodes, groups["LEFT"] | groups["RIGHT"], len(elements))
            def mises_squared(s):
                xx, yy, zz, xy, xz, yz = s
                return 0.5*((xx-yy)**2 + (yy-zz)**2 + (zz-xx)**2) + 3*(xy**2 + xz**2 + yz**2)
            peak = max(stresses, key=lambda key: mises_squared(stresses[key]))
            summary["gauss_von_mises_max_MPa"] = sqrt(mises_squared(stresses[peak]))
            summary["gauss_von_mises_element_point"] = list(peak)
    write_json(output / "resume.json", summary)
    print(output.parent.name, output.name, summary["execution_status"], summary["numerical_status"],
          summary.get("in_plane_mm"), summary.get("normal_mm"), summary.get("reason", ""), flush=True)
    return summary


def main():
    source, output = map(Path, sys.argv[1:3])
    output.mkdir(exist_ok=False)

    def series(name):
        return {
            "plane_mesh_16": calculate(source / name / "grossier", output / name / "plane-16", 0),
            "plane_mesh_10": calculate(source / name / "fin", output / name / "plane-10", 0),
            "bow_mesh_16": calculate(source / name / "grossier", output / name / "galbe-16", INITIAL_BOW_MM),
        }

    with ThreadPoolExecutor(max_workers=2) as pool:
        result = dict(zip(FORMATS, pool.map(series, FORMATS)))
    write_json(output / "comparaison.json", result)


if __name__ == "__main__":
    main()
