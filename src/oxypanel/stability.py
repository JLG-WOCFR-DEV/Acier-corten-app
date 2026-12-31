"""Experimental stability and elastic unloading of an upright panel under self-weight."""

import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .mechanical_case import MechanicalCase, file_digest, write_json
from .mechanical_decks import quadratic_mesh, write_case_decks
from .mechanical_study import verified_json
from .model import InputError
from .solver_runner import execute


def study(
    folder,
    destination,
    imperfection_mm,
    shape="global_quadratic_bow",
    modes_only=False,
    *,
    include_shapes=False,
    on_level=None,
):
    folder = Path(folder)
    if shape not in ("global_quadratic_bow", "mode_1"):
        raise InputError("Forme du défaut inconnue.")
    if type(imperfection_mm) not in (int, float) or not math.isfinite(imperfection_mm) or imperfection_mm == 0:
        raise InputError("Un défaut initial signé non nul en mm est requis.")
    if (folder / "study.json").is_file():
        if not modes_only:
            return _refined_cycle(folder, Path(destination), imperfection_mm, shape, on_level)
        return _refined_modes(folder, Path(destination), imperfection_mm, include_shapes, on_level)
    return _single_mesh(
        folder, destination, imperfection_mm, shape, modes_only, include_shapes, verified_json(folder, "run.json")
    )


def _single_mesh(
    folder, destination, imperfection_mm, shape, modes_only, include_shapes, run, *, cycle_fields=False, reference=None
):
    case = MechanicalCase.from_dict(run["case"])
    vertical = case.support == "clamped_bottom" and list(case.loads.gravity_m_s2) == [0, -9.80665, 0]
    horizontal = case.support == "simply_supported_perimeter" and list(case.loads.gravity_m_s2) == [0, 0, -9.80665]
    if (
        run["execution_status"] != "completed"
        or run["numerical_status"] != "satisfactory"
        or ((modes_only or cycle_fields) and case.loads.application == "repeated")
        or case.loads.pressure_MPa != 0
        or not (vertical or horizontal)
        or (horizontal and (modes_only or shape == "mode_1"))
    ):
        raise InputError("Calcul équilibré de poids propre requis avec une pose compatible.")
    mesh_file = run["artifacts"]["mesh"]
    mesh = verified_json(folder, mesh_file)
    return _solve_mesh(
        case,
        mesh,
        destination,
        file_digest(folder / "run.json"),
        file_digest(folder / mesh_file),
        imperfection_mm,
        shape,
        modes_only=modes_only,
        include_shapes=include_shapes,
        cycle_fields=cycle_fields,
        reference=reference,
    )


def _solve_mesh(
    case,
    mesh,
    destination,
    source_run_sha256,
    mesh_sha256,
    imperfection_mm,
    shape,
    *,
    modes_only,
    include_shapes,
    cycle_fields,
    reference=None,
):
    vertical = case.support == "clamped_bottom"
    out = Path(destination)
    out.mkdir(exist_ok=False)
    modes = out / "flambement"
    meta = write_case_decks(case, mesh, modes)
    template = (modes / "panel.inp").read_text()
    model, static = template.split("*STEP\n*STATIC\n")
    forces = static.split("*NODE PRINT", 1)[0]
    if vertical and (not cycle_fields or (shape == "mode_1" and reference is None)):
        (modes / "panel.inp").write_text(model + "*STEP\n*BUCKLE\n4\n" + forces + "*NODE FILE\nU\n*END STEP\n")
        calculation = execute(modes, "calculix", case.resources)
    elif vertical:
        calculation = {"execution_status": "not_requested"}
    else:
        calculation = {"execution_status": "not_applicable"}
        shape = "simply_supported_sinusoidal_bow"
    report = {
        "source_run_sha256": source_run_sha256,
        "source_mesh_sha256": mesh_sha256,
        "qualification": "experimental",
        "buckling_status": calculation["execution_status"],
        "factors": [],
        "numerical_status": "not_evaluated",
        "permanent_set": "not_computed",
        "convergence": "single_mesh",
        "imperfection_shape": shape,
        "solver_image_id": calculation.get("image_id"),
        "imperfection_mm": imperfection_mm,
        "material_law": "linear_elastic",
        "unload_status": "not_evaluated",
    }
    if calculation["execution_status"] == "cancelled":
        write_json(out / "study.json", report)
        return report
    if calculation["execution_status"] == "completed":
        dat = (modes / "calculix/panel.dat").read_text()
        factors = [(int(i), float(v)) for i, v in re.findall(r"^\s*(\d+)\s+([-+0-9.Ee]+)\s*$", dat, re.M)]
        values = [v for _, v in factors]
        if (
            [i for i, _ in factors] == [1, 2, 3, 4]
            and all(math.isfinite(v) and v > 0 for v in values)
            and values == sorted(values)
        ):
            report["factors"] = values
        else:
            report["buckling_status"] = "indeterminate"

    modal_field = {}
    shapes = [] if include_shapes else None
    if report["factors"]:
        try:
            modal_field, report["mode_peaks"] = _modal_field(modes, report["factors"], shapes)
        except (ValueError, OSError, KeyError, IndexError):
            report["buckling_status"] = "indeterminate"
    if modes_only:
        report["artifacts_sha256"] = {
            str(p.relative_to(out)): file_digest(p)
            for p in (modes / "panel.inp", modes / "calculix/panel.frd", modes / "calculix/panel.dat")
            if p.is_file()
        }
        write_json(out / "study.json", report)
        if include_shapes and report["buckling_status"] == "completed":
            report["display"] = _display_mesh(mesh, shapes)
        return report
    if reference is not None:
        nominal = json.loads((modes / "calculix-nodes.json").read_text())
        tags = list(nominal)
        import numpy as np

        sampled = reference.at(np.array([nominal[tag][:2] for tag in tags]))
        if sampled is None:
            raise InputError("Le maillage ne couvre pas le défaut modal de référence.")
        modal_field = dict(zip(map(int, tags), sampled[:, 0], strict=True))
    if shape == "mode_1" and not modal_field:
        write_json(out / "study.json", report)
        return report
    cycle = out / "decharge"
    cycle.mkdir()
    (cycle / "panel.inp").write_text(
        _cycle_deck(case, model, forces, imperfection_mm, shape, modal_field, cycle_fields)
    )
    calculation = execute(cycle, "calculix", case.resources)
    if cycle_fields and shape == "mode_1" and reference is None and calculation["execution_status"] == "completed":
        if report["solver_image_id"] != calculation.get("image_id"):
            raise InputError("Image CalculiX différente entre le défaut modal et le cycle.")
    report["solver_image_id"] = calculation.get("image_id")
    report["unload_status"] = calculation["execution_status"]
    if calculation["execution_status"] == "completed":
        text = (cycle / "calculix/panel.dat").read_text()
        loads = json.loads((modes / "loads.json").read_text())
        nominal = json.loads((modes / "calculix-nodes.json").read_text())
        nodes = {int(k): v for k, v in nominal.items()}
        fixed = {int(k) for k in loads["calculix_constraints"]}
        displacements = _vectors(text, "displacements", "ALLN", set(nodes))
        reactions = _vectors(text, "forces", "FIXED", fixed)
        if set(displacements) == {1.0, 2.0}:
            phases = {}
            for stamp, field in displacements.items():
                node = max(field, key=lambda k: math.hypot(*field[k]))
                normal = max(field, key=lambda k: abs(field[k][2]))
                phase = {
                    "peak_position_mm": nodes[node],
                    "peak_vector_mm": field[node],
                    "peak_resultant_mm": math.hypot(*field[node]),
                    "peak_normal_mm": field[normal][2],
                    "peak_normal_position_mm": nodes[normal],
                }
                if set(reactions) == {1.0, 2.0}:
                    scale = 1 if stamp == 1.0 else 0
                    residual = [
                        sum(r[i] for r in reactions[stamp].values())
                        + scale
                        * (meta["applied_force_N"][i] - sum(loads["calculix"].get(str(n), [0, 0, 0])[i] for n in fixed))
                        for i in range(3)
                    ]
                    phase["force_residual_N"] = residual
                    phase["force_balanced"] = math.hypot(*residual) <= max(
                        1e-6, math.hypot(*meta["applied_force_N"]) * 0.005
                    )
                phases["loaded" if stamp == 1.0 else "unloaded"] = phase
            report["phases"] = phases
            report["numerical_status"] = (
                "force_balance_checked" if all(p.get("force_balanced") for p in phases.values()) else "indeterminate"
            )
        else:
            report["numerical_status"] = "indeterminate"
    report["artifacts_sha256"] = {
        str(p.relative_to(out)): file_digest(p)
        for base in (modes, cycle)
        for p in (
            base / "panel.inp",
            base / "calculix/panel.dat",
            base / "calculix/panel.frd",
            base / "calculix/run.json",
        )
        if p.is_file()
    }
    write_json(out / "study.json", report)
    if cycle_fields and report["numerical_status"] == "force_balance_checked":
        from .stress_convergence import extract

        report["stress_field"] = extract(text, mesh)
        vectors = {node: displacements[1.0][node] + displacements[2.0][node] for node in nodes}
        surface = _display_mesh(mesh, [vectors])
        surface["values"] = surface.pop("normal_modes")[0]
        report["surface"] = surface
        if shape == "mode_1" and reference is None:
            from .modal_convergence import SurfaceSampler

            ref = _display_mesh(mesh, [modal_field])
            report["reference"] = SurfaceSampler(ref, [[v] for v in ref["normal_modes"][0]])
    return report


def _cycle_deck(case, model, forces, imperfection_mm, shape, modal_field, cycle_fields):
    header, rest = model.split("*NODE,NSET=ALLN\n")
    nodes, elements = rest.split("*ELEMENT", 1)
    coords = {}
    for row in nodes.splitlines():
        tag, x, y, z = row.split(",")
        if case.support != "clamped_bottom":
            bow = math.sin(math.pi * float(x) / case.width_mm) * math.sin(math.pi * float(y) / case.height_mm)
        else:
            bow = modal_field[int(tag)] if shape == "mode_1" else (float(y) / case.height_mm) ** 2
        offset = imperfection_mm * bow
        coords[int(tag)] = f"{tag}, {x}, {y}, {float(z) + offset:.14g}"
    # A smooth bow preserves the bottom position and slope. Dead loads use the nominal metal mass.
    imperfect = header + "*NODE,NSET=ALLN\n" + "\n".join(coords.values()) + "\n*ELEMENT" + elements
    step = "*STEP,NLGEOM,INC=200\n*STATIC\n0.1,1.,0.00001,0.2\n"
    output = "*NODE PRINT,NSET=ALLN,FREQUENCY=999999\nU\n*NODE PRINT,NSET=FIXED,FREQUENCY=999999\nRF\n"
    if cycle_fields:
        output += "*EL PRINT,ELSET=PLATE,FREQUENCY=999999\nS\n"
    output += "*END STEP\n"
    return imperfect + step + forces + output + step + f"*CLOAD,OP=NEW\n{min(coords)},1,0.\n" + output


def _vectors(text, quantity, group, expected):
    pattern = (
        rf"^\s*{quantity} \([^\n]+\) for set {group} and time\s+(\S+)[ \t]*\n[ \t]*\n((?:[ \t]+\d+[ \t]+[^\n]+\n?)+)"
    )
    result = {}
    for stamp, block in re.findall(pattern, text, re.M):
        try:
            rows = [line.split() for line in block.splitlines()]
            if any(len(row) != 4 for row in rows):
                return {}
            field = {int(tag): [float(x), float(y), float(z)] for tag, x, y, z in rows}
            time = float(stamp)
            if set(field) != expected or len(rows) != len(field) or time in result:
                return {}
            if not all(math.isfinite(v) for xyz in field.values() for v in xyz):
                return {}
            result[time] = field
        except ValueError:
            return {}
    return result


def _modal_field(folder, factors, shapes=None):
    """Average expanded shell layers at nominal nodes before normalizing the mode."""
    import numpy as np
    from scipy.spatial import cKDTree

    nominal = json.loads((folder / "calculix-nodes.json").read_text())
    ids = list(map(int, nominal))
    xy = np.array(list(nominal.values()))[:, :2]
    section = None
    factor = None
    coords, mode = {}, {}
    fields = []
    ended = False
    for line in (folder / "calculix/panel.frd").read_text().splitlines():
        if line.startswith("    2C"):
            section = "coordinates"
        elif line.startswith("  100CL"):
            factor = float(line.split()[2])
        elif line.startswith(" -4"):
            section = line.split()[1]
        elif line.startswith(" -1") and section in ("coordinates", "DISP"):
            node = int(line[3:13])
            if section == "coordinates":
                coords[node] = [float(line[i : i + 12]) for i in (13, 25)]
            elif factor:
                mode[node] = float(line[37:49])
        elif line.startswith(" -3"):
            if section == "DISP" and mode:
                if mode.keys() != coords.keys():
                    raise InputError("Forme modale incomplète.")
                fields.append((factor, mode))
                mode = {}
            section = None
        elif line.startswith(" 9999"):
            ended = True
    if not ended or len(fields) != len(factors):
        raise InputError("Modes absents du FRD.")
    distances, nearest = cKDTree(xy).query(list(coords.values()), k=2)
    if np.any(distances[:, 0] > max(1, np.max(np.abs(xy))) * 1e-5) or np.any(distances[:, 1] <= 2 * distances[:, 0]):
        raise InputError("Association ambiguë des nœuds modaux.")
    counts = np.bincount(nearest[:, 0], minlength=len(ids))
    if np.any(counts == 0):
        raise InputError("Nœuds modaux manquants.")
    first, peaks = {}, []
    for i, (factor, values) in enumerate(fields):
        z = np.bincount(nearest[:, 0], weights=[values[n] for n in coords], minlength=len(ids)) / counts
        peak = int(np.argmax(np.abs(z)))
        if not np.isfinite(z).all() or not math.isclose(factor, factors[i], rel_tol=1e-5) or not z[peak]:
            raise InputError("Forme modale non exploitable.")
        peaks.append({"mode": i + 1, "factor": factor, "normal_peak_position_mm": xy[peak].tolist()})
        if not i or (shapes is not None and i < 3):
            normalized = dict(zip(ids, (z / z[peak]).tolist()))
            if not i:
                first = normalized
            if shapes is not None:
                shapes.append(normalized)
    return first, peaks


def _display_mesh(mesh, shapes):
    """Keep S6 midside values and the original openings in the modal surface."""
    nodes, cells, _ = quadratic_mesh({int(k): v for k, v in mesh["nodes"].items()}, mesh["triangles"])
    indices = {node: i for i, node in enumerate(nodes)}
    triangles = []
    for cell in cells:
        a, b, c, ab, bc, ca = (indices[tag] for tag in cell)
        triangles.extend(((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)))
    return {
        "points_mm": [xy[:2] for xy in nodes.values()],
        "triangles": triangles,
        "normal_modes": [[field[node] for node in nodes] for field in shapes],
    }


def _verified_levels(folder, on_level):
    from .mechanical_case import case_identity

    source = verified_json(folder, "study.json")
    entries = source["runs"]
    if (
        source["execution_status"] != "completed"
        or source["numerical_status"] != "satisfactory"
        or not 3 <= len(entries) <= 4
        or not source.get("physical_sha256")
    ):
        raise InputError("Une étude statique satisfaisante à trois ou quatre niveaux est requise.")
    previous_size = None
    for level, entry in enumerate(entries, 1):
        name = f"level-{level}"
        path = folder / name
        if entry["directory"] != name or path.resolve().parent != folder.resolve():
            raise InputError("Répertoire de niveau incorrect.")
        run = verified_json(path, "run.json")
        size = run["case"]["mesh"]["size_mm"]
        if (
            case_identity(run["case"]) != case_identity(source["case"])
            or run.get("physical_sha256") != source["physical_sha256"]
            or (source["case"].get("source_sha256") and run.get("source_sha256") != source["case"]["source_sha256"])
            or run.get("input_sha256") != entry["input_sha256"]
            or size != entry["mesh_size_mm"]
            or (previous_size is not None and size >= previous_size)
        ):
            raise InputError("Niveaux de maillage incompatibles.")
        if on_level:
            on_level(level, len(entries))
        previous_size = size
        yield level, name, path, run, size


def _refined_modes(folder, destination, amplitude, include_shapes, on_level):
    from .modal_convergence import FACTOR_TOLERANCE, MIN_MAC, compare_levels

    destination.mkdir(exist_ok=False)
    levels = []
    summary = {
        "qualification": "experimental",
        "source_study_sha256": file_digest(folder / "study.json"),
        "convergence": "not_evaluated",
        "factor_tolerance": FACTOR_TOLERANCE,
        "minimum_mac": MIN_MAC,
        "levels": levels,
        "buckling_status": "indeterminate",
        "factors": [],
    }
    previous = None
    for level, name, path, run, size in _verified_levels(folder, on_level):
        current = _single_mesh(path, destination / name, amplitude, "global_quadratic_bow", True, True, run)
        if current["buckling_status"] != "completed":
            summary.update(buckling_status=current["buckling_status"], failed_level=level)
            break
        display = current["display"]
        if previous and (not current["solver_image_id"] or current["solver_image_id"] != previous["solver_image_id"]):
            raise InputError("Image CalculiX différente ou inconnue entre niveaux.")
        row = {
            "size_mm": size,
            "local_size_mm": run["case"]["mesh"].get("local_size_mm"),
            "study_sha256": file_digest(destination / name / "study.json"),
            "triangles": len(display["triangles"]) // 4,
            "factors": current["factors"][:3],
            "source_mesh_sha256": current["source_mesh_sha256"],
        }
        if previous:
            if row["triangles"] <= levels[-1]["triangles"]:
                raise InputError("Le raffinement n’a pas augmenté le nombre de triangles.")
            row["comparisons"] = compare_levels(previous, current)
        levels.append(row)
        previous = current
    else:
        converged = all(r["passed"] for r in levels[-1]["comparisons"])
        summary.update(
            buckling_status="completed",
            convergence="converged" if converged else "not_converged",
            factors=previous["factors"][:3],
            solver_image_id=previous["solver_image_id"],
        )
    write_json(destination / "study.json", summary)
    if include_shapes and summary["buckling_status"] == "completed":
        summary["display"] = previous["display"]
    return summary


def _refined_cycle(folder, destination, amplitude, shape, on_level):
    from .cycle_convergence import ABSOLUTE_MM, RELATIVE, compare_phases
    from . import stress_convergence

    destination.mkdir(exist_ok=False)
    levels = []
    summary = dict(
        qualification="experimental",
        permanent_set="not_computed",
        material_law="linear_elastic",
        source_study_sha256=file_digest(folder / "study.json"),
        imperfection_mm=amplitude,
        absolute_tolerance_mm=ABSOLUTE_MM,
        relative_tolerance=RELATIVE,
        levels=levels,
        unload_status="indeterminate",
        convergence="not_evaluated",
        numerical_status="indeterminate",
    )
    summary["stress_convergence"] = "not_evaluated"
    previous_stress = None
    reference = previous = None
    for level, name, path, run, size in _verified_levels(folder, on_level):
        current = _single_mesh(
            path, destination / name, amplitude, shape, False, False, run, cycle_fields=True, reference=reference
        )
        summary["imperfection_shape"] = current["imperfection_shape"]
        if current["numerical_status"] != "force_balance_checked":
            status = current["unload_status"]
            if status == "not_evaluated":
                status = current["buckling_status"]
            summary.update(
                failed_level=level,
                unload_status=status if status in ("timed_out", "failed", "cancelled") else "indeterminate",
            )
            break
        surface = current.pop("surface")
        if "reference" in current:
            reference = current.pop("reference")
            summary["imperfection_reference_mesh_sha256"] = current["source_mesh_sha256"]
        count = len(surface["triangles"]) // 4
        image = current["solver_image_id"]
        if not image or (levels and (count <= levels[-1]["triangles"] or image != summary["solver_image_id"])):
            raise InputError("Maillage non raffiné ou image CalculiX incompatible entre niveaux.")
        row = dict(
            size_mm=size,
            local_size_mm=run["case"]["mesh"].get("local_size_mm"),
            triangles=count,
            study_sha256=file_digest(destination / name / "study.json"),
            source_mesh_sha256=current["source_mesh_sha256"],
            phases=current["phases"],
        )
        stress = current.pop("stress_field")
        row["stress_peaks"] = stress["peaks"] if stress is not None else None
        if previous_stress is not None and stress is not None:
            row["stress_checks"] = stress_convergence.compare(previous_stress, stress)
        previous_stress = stress
        if previous is not None:
            row["comparisons"] = compare_phases(previous, surface, levels[-1]["phases"], row["phases"])
        levels.append(row)
        summary["solver_image_id"] = image
        previous = surface
    else:
        checks = levels[-1].get("stress_checks")
        if all(row.get("stress_checks") for row in levels[1:]):
            summary["stress_convergence"] = (
                "converged" if all(c["passed"] for c in checks.values()) else "not_converged"
            )
        last = levels[-1]["comparisons"]
        passed = last is not None and all(check["passed"] for check in last.values())
        summary.update(
            unload_status="completed",
            numerical_status="force_balance_checked",
            convergence="converged" if passed else "not_converged",
        )
    write_json(destination / "study.json", summary)
    return summary


def project_modes(path, panel, run_id, *, on_level=None):
    return _project_study(
        path, panel, run_id, modes_only=True, amplitude=0.4, shape="global_quadratic_bow", on_level=on_level
    )


def project_cycle(path, panel, run_id, amplitude, shape, *, on_level=None):
    return _project_study(path, panel, run_id, modes_only=False, amplitude=amplitude, shape=shape, on_level=on_level)


def _project_study(path, panel, run_id, *, modes_only, amplitude, shape, on_level):
    """Read an immutable, verified result and run the follow-up solve outside the project."""
    from . import projects

    root, project = projects.load(path)
    if type(panel) is not int or panel not in (1, 2, 3):
        raise InputError("Panneau invalide.")
    record = next((r for r in project["history"] if r["id"] == run_id and r["panel"] == panel), None)
    if record is None:
        return {"status": "unavailable", "reason": "Calcul absent de ce panneau."}

    def current(snapshot):
        return (
            not snapshot["dirty"]
            and record in snapshot["history"]
            and record["revision"] == snapshot["active_revision"]
            and record["configuration_sha256"]
            == projects.digest({"settings": snapshot["settings"], "mechanical": snapshot["mechanical"]})
        )

    if not current(project):
        raise InputError("Ce calcul appartient à une configuration antérieure.")
    data, _ = projects.bound_result(root, project, record)
    if data["execution_status"] != "completed" or data["numerical_status"] != "satisfactory":
        raise InputError("Un calcul terminé et numériquement satisfaisant est requis.")
    folder = projects.local_file(root, record["directory"]) / "result"
    if not modes_only and not record["study"]:
        raise InputError("Activez l’étude de convergence statique pour comparer plusieurs maillages.")
    with TemporaryDirectory(prefix="oxy-stabilite-") as temp:
        report = study(
            folder,
            Path(temp) / "result",
            amplitude,
            shape,
            modes_only=modes_only,
            include_shapes=modes_only,
            on_level=on_level,
        )
    if not current(projects.load(root)[1]):
        raise InputError("Le panneau ou sa configuration a changé pendant le calcul.")
    if not modes_only:
        if report["unload_status"] != "completed":
            reason = {
                "indeterminate": "Déplacements ou bilan des réactions incomplets.",
                "cancelled": "Cycle annulé.",
                "timed_out": "Délai du solveur dépassé.",
            }
            return {
                "status": "unavailable",
                "reason": f"Maillage {report['failed_level']} · "
                + reason.get(report["unload_status"], "Échec de CalculiX."),
            }
        return {"status": "completed", "panel": panel, "run_id": run_id, "revision_id": record["revision"], **report}
    if report["buckling_status"] != "completed":
        reasons = {
            "cancelled": "Étude annulée.",
            "timed_out": "Délai du solveur dépassé.",
            "indeterminate": "Facteurs ou formes modales incomplets.",
        }
        return {
            "status": "unavailable",
            "reason": reasons.get(report["buckling_status"], "Échec de CalculiX. Vérifiez le diagnostic du solveur."),
        }
    return {
        "status": "completed",
        "panel": panel,
        "run_id": run_id,
        "revision_id": record["revision"],
        "qualification": report["qualification"],
        "convergence": report["convergence"],
        "factors": report["factors"][:3],
        **({k: report[k] for k in ("levels", "factor_tolerance", "minimum_mac")} if record["study"] else {}),
        **report["display"],
    }
