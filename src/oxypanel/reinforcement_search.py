"""Automated search for local reinforcements that lower the peak normal deflection.

Candidates come from the current displacement field: bridges from the most mobile
metal to a stiffer edge of the same opening, local fillets, and local thickening.
Each round screens a few candidates with the mechanical solver on a coarse mesh and
keeps the best one. A second phase then targets the remaining cutting warnings
(thin necks, dense cuts, open area): repairs are ranked by the cutting analysis and
kept only if the deflection stays within bounds. The final geometry is checked on
finer meshes. The result is an ordinary correction proposal (``reinforcement_set``);
nothing is applied here.
"""

import shutil
import tempfile
import time
import uuid
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely import wkt

from . import reinforcement_solutions as solutions
from .geometry import metal_signature, polygons  # noqa: F401
from .mechanical_case import file_digest, number, read_json, strict, write_json
from .model import InputError, Settings
from .reinforcement_candidates import (  # noqa: F401
    _bridge_candidates,
    _findings,
    _hot_centers,
    _neck_chord,
    _necks,
    _ring_samples,
    _round_point,
    badness,
    finding_codes,
    generate_candidates,
    repair_candidates,
)
from .reinforcement_mesh import (  # noqa: F401
    MAX_PROBES,
    MB_PER_THOUSAND_TRIANGLES,
    MESH_BUDGETS,
    MESH_LABELS,
    MESH_LIMITS,
    MODEL_SIMPLIFY_MM,
    SIZE_SOURCE_POLICY,
    TRIANGLES_PER_AREA,
    TRIANGLES_PER_AREA_MIN,
    _half_up,
    mesh_counter,
    mesh_plan,
    model_geometry,
    search_mesh,
    triangle_budget,
)
from .reinforcement_sensitivity import extract_sensitivity, rank_sensitivity_regions  # noqa: F401
from .reinforcement_steps import (  # noqa: F401
    IGNORED_FINDINGS,
    MAX_FILL_FRACTION,
    MAX_STEPS,
    REMOVED_TOLERANCE_MM2,
    STEP_KINDS,
    _apply_step,
    _closing,
    _density,
    _min_void_area,
    _position,
    _void_counts,
    _voids,
    aggravation,
    apply_steps,
    check_change,
    describe,
    validate_steps,
)
from .search_capacity import Capacity, Runner, RunResourceError, run_memory_mb
from .search_resume import FOLDER as RESUME_FOLDER, ResumeStore
from .svg import write_svg

PROVISIONAL_NOTICE = (
    "Recherche automatique sous le cas mécanique du projet (appuis idéaux, charges saisies). "
    "Flèches comparatives seulement : ni vent réel, ni fixations, ni voile de découpe. "
    "Règles Oxymax non confirmées."
)


# ------------------------------------------------------------------------ search


def _field(result):
    nodes = np.asarray(result["nodes"], dtype=float)
    u = np.abs(np.asarray(result["uz"], dtype=float))
    field = {"nodes": nodes, "u": u, "tree": cKDTree(nodes), "peak": float(result["max_displacement_mm"])}
    sens = result.get("sensitivity")
    if isinstance(sens, dict) and sens.get("points") is not None and sens.get("energy") is not None:
        pts = np.asarray(sens["points"], dtype=float)
        energy = np.asarray(sens["energy"], dtype=float)
        if len(pts) and len(pts) == len(energy) and float(energy.max()) > 0.0:
            field.update(
                sens_points=pts,
                sens_energy=energy,
                sens_peak=float(energy.max()),
                sens_tree=cKDTree(pts),
                sens_source=sens.get("source"),
            )
    return field


def _peak_position(result):
    u = np.abs(np.asarray(result["uz"], dtype=float))
    x, y = np.asarray(result["nodes"], dtype=float)[int(u.argmax())]
    return [round(float(x), 2), round(float(y), 2)]


# Repairs whose deflection is checked in each round. A constant: tied to the number of simultaneous
# runs, it made the retained repair depend on the machine.
REPAIR_CHECKS = 2


def search(
    original,
    settings,
    solve,
    *,
    analyze,
    target_mm=None,
    max_rounds=3,
    candidates_per_round=6,
    screen_mesh_mm=6.0,
    verify_meshes_mm=(3.0,),
    preserved=None,
    max_added_mass_g=None,
    min_gain=0.02,
    parallel=3,
    capacity=None,
    repair=True,
    max_repair_rounds=10,
    max_bridge_length_mm=None,
    alternatives=True,
    sensitivity_guided=True,
    bridge_sensitivity_weight=0.0,
    progress=lambda message: None,
    show=lambda best: None,
):
    """Greedy screened search. ``solve(geometry, mesh_mm, label)`` returns
    ``{'max_displacement_mm', 'nodes' (SVG y-down mm), 'uz', 'summary'}`` or raises.

    ``parallel`` and ``capacity(mesh_mm, wanted)`` bound the simultaneous runs; neither changes
    the steps retained. ``show`` receives the best screened geometry so far, never a verified one,
    or None when the search goes back to the original. With ``alternatives``, up to two other
    screened geometries are calculated on the same verification meshes (reinforcement_solutions)."""
    started = time.perf_counter()
    runner = Runner(solve, parallel, capacity, progress)
    with runner.phase("generation"):
        base_analysis = analyze(original)
    kg_per_mm2 = settings.thickness_mm * settings.density_kg_m3 * 1e-9
    progress(f"Calcul de référence (maille {screen_mesh_mm:g} mm)")
    base = runner.one(original, screen_mesh_mm, "reference", "reference")
    current_field = _field(base)
    steps, rounds, stop = [], [], "max_rounds"
    screened = []
    geometry = original

    for index in range(1, max_rounds + 1):
        start_peak = current_field["peak"]
        if target_mm is not None and start_peak <= target_mm:
            stop = "target_reached"
            break
        if len(steps) >= MAX_STEPS:
            break
        progress(f"Tour {index} : recherche de candidats autour de la flèche de {start_peak:.4f} mm")
        records, queue = [], []
        with runner.phase("generation"):
            for n, step in enumerate(
                generate_candidates(
                    geometry,
                    current_field,
                    settings,
                    max_bridge_length_mm=max_bridge_length_mm,
                    sensitivity_guided=sensitivity_guided,
                    bridge_sensitivity_weight=bridge_sensitivity_weight,
                ),
                1,
            ):
                if len(queue) >= candidates_per_round:
                    break
                label = f"tour-{index}-candidat-{n}"
                entry = {
                    "label": label,
                    "description": describe(step),
                    "step": step,
                    "status": "rejected",
                    "reason": None,
                    "max_displacement_mm": None,
                    "added_area_mm2": None,
                }
                records.append(entry)
                if entry_reason := solutions.over_long(step, max_bridge_length_mm):
                    entry["reason"] = entry_reason
                    continue
                try:
                    changed = apply_steps(original, validate_steps(steps + [step], settings), settings, preserved)
                except (InputError, ValueError, shapely.errors.GEOSException) as exc:
                    entry["reason"] = f"Géométrie impossible : {exc}"
                    continue
                entry["added_area_mm2"] = round(changed.difference(geometry).area, 3)
                reason = check_change(geometry, changed, settings, preserved)
                if reason is None and max_added_mass_g is not None:
                    if changed.difference(original).area * kg_per_mm2 * 1000 > max_added_mass_g:
                        reason = f"Ajout de métal au-delà de {max_added_mass_g:g} g."
                if reason is None:
                    reason = aggravation(base_analysis, analyze(changed))
                if reason:
                    entry["reason"] = reason
                    continue
                queue.append((label, step, changed))
        if not queue:
            rounds.append({"round": index, "start_mm": start_peak, "candidates": records, "accepted": None})
            stop = "no_candidate"
            break
        progress(f"Tour {index} : criblage de {len(queue)} candidats (maille {screen_mesh_mm:g} mm)")
        outcomes = runner.batch([(changed, label) for label, _step, changed in queue], screen_mesh_mm, "screening")
        by_label = {entry["label"]: entry for entry in records}
        best = None
        for (label, step, changed), (result, error) in zip(queue, outcomes):
            entry = by_label[label]
            if error is not None:
                entry.update(status="failed", reason=str(error))
                continue
            entry.update(status="screened", max_displacement_mm=result["max_displacement_mm"])
            screened.append(
                {"steps": steps + [step], "geometry": changed, "screen_mm": result["max_displacement_mm"]}
            )
            if best is None or result["max_displacement_mm"] < best[3]["max_displacement_mm"]:
                best = (label, step, changed, result)
        accepted = None
        if best is not None and best[3]["max_displacement_mm"] <= start_peak * (1 - min_gain):
            accepted = best[0]
            steps.append(best[1])
            geometry = best[2]
            current_field = _field(best[3])
        rounds.append({"round": index, "start_mm": start_peak, "candidates": records, "accepted": accepted})
        if accepted is None:
            stop = "no_gain"
            break
        progress(f"Tour {index} : {by_label[accepted]['description']} → {current_field['peak']:.4f} mm")
        show(_best(geometry, steps, current_field["peak"], base))
    else:
        if target_mm is not None and current_field["peak"] <= target_mm:
            stop = "target_reached"
    # The stiffest path itself, before its cutting repairs, is not another answer.
    pool = [item for item in screened if item["steps"] != steps]
    repair_report = None
    if repair:
        stiff_peak = current_field["peak"]
        allowed = stiff_peak * (1 + min_gain) if target_mm is None else max(target_mm, stiff_peak * (1 + min_gain))
        context = {
            "original": original,
            "settings": settings,
            "analyze": analyze,
            "preserved": preserved,
            "budget_g": max_added_mass_g,
            "max_bridge_length_mm": max_bridge_length_mm,
            "kg_per_mm2": kg_per_mm2,
            "screen_mesh_mm": screen_mesh_mm,
            "runner": runner,
            "progress": progress,
            "stiff_peak": stiff_peak,
            "show": lambda geometry, steps, peak: show(_best(geometry, steps, peak, base) if steps else None),
        }
        repair_report, geometry, steps, result = _repair(
            context, geometry, steps, allowed, max_repair_rounds, base_analysis
        )
        if result is not None:
            current_field = _field(result)
    if not steps:
        # Read in French: decimal comma (recette 2.4).
        gain_text = f"{min_gain * 100:g}".replace(".", ",")
        start_text = f"{base['max_displacement_mm']:.4f}".replace(".", ",")
        raise InputError(
            f"Aucun renfort candidat ne réduit la flèche d’au moins {gain_text} % ({start_text} mm au départ)"
            + (" et aucun constat de découpe n’est corrigeable." if repair else ".")
        )
    others, admitted = [], None
    if alternatives and verify_meshes_mm:
        others, admitted = solutions.pick(
            original,
            {"steps": steps, "geometry": geometry, "screen_mm": current_field["peak"]},
            pool,
            baseline_mm=base["max_displacement_mm"],
            target_mm=target_mm,
        )
        if repair:
            others = _repair_others(context, geometry, others, admitted, min_gain, max_repair_rounds, base_analysis)
    answers = [{"steps": steps, "geometry": geometry}, *others]
    for answer in answers:
        answer.update(verification=[], error=None)
    for mesh in verify_meshes_mm:
        count = f", {len(others)} autre{'s' if len(others) > 1 else ''} solution{'s' if len(others) > 1 else ''}"
        progress(f"Vérification sur maille {mesh:g} mm (référence et renforcé{count if others else ''})")
        running = [answer for answer in answers if answer["error"] is None]
        labels = ["renforce" if answer is answers[0] else f"solution-{answers.index(answer) + 1}" for answer in running]
        (reference, reference_error), *outcomes = runner.batch(
            [
                (original, f"verification-{mesh:g}-reference"),
                *((answer["geometry"], f"verification-{mesh:g}-{label}") for answer, label in zip(running, labels)),
            ],
            mesh,
            "verification",
        )
        if reference_error or outcomes[0][1]:
            raise reference_error or outcomes[0][1]
        for answer, (final, error) in zip(running, outcomes):
            if error is not None:
                # Another answer that fails takes nothing away from the main one: it stays to be calculated.
                answer["error"] = str(error)
                continue
            answer["verification"].append(
                {
                    "mesh_mm": mesh,
                    "baseline_mm": reference["max_displacement_mm"],
                    "final_mm": final["max_displacement_mm"],
                    "improvement_percent": 100 * (1 - final["max_displacement_mm"] / reference["max_displacement_mm"]),
                    "baseline_peak_svg_mm": _peak_position(reference),
                    "final_peak_svg_mm": _peak_position(final),
                    "baseline_run": reference.get("summary"),
                    "final_run": final.get("summary"),
                }
            )
    verification = answers[0]["verification"]
    finest = min(verification, key=lambda item: item["mesh_mm"]) if verification else None
    added = geometry.difference(original).area
    return {
        "steps": steps,
        "geometry": geometry,
        "others": others,
        "report": {
            "schema_version": 1,
            "screen_mesh_mm": screen_mesh_mm,
            "verify_meshes_mm": list(verify_meshes_mm),
            "target_mm": target_mm,
            "max_bridge_length_mm": max_bridge_length_mm,
            "alternatives_admitted_mm": admitted,
            "baseline_screen_mm": base["max_displacement_mm"],
            "baseline_peak_svg_mm": _peak_position(base),
            "final_screen_mm": current_field["peak"],
            "rounds": rounds,
            "verification": verification,
            "meets_target": None if target_mm is None or finest is None else finest["final_mm"] <= target_mm,
            "stop_reason": stop,
            **({"repair": repair_report} if repair_report is not None else {}),
            "added_area_mm2": round(added, 3),
            "added_mass_g": round(added * kg_per_mm2 * 1000, 3),
            **runner.report(),
            "elapsed_seconds": round(time.perf_counter() - started, 1),
            "notice": PROVISIONAL_NOTICE,
        },
    }


def _best(geometry, steps, peak_mm, base):
    return {
        "geometry": geometry,
        "steps": len(steps),
        "description": describe(steps[-1]),
        "start_mm": base["max_displacement_mm"],
        "max_displacement_mm": peak_mm,
    }


def _repair_others(context, main, others, admitted_mm, min_gain, max_rounds, base_analysis):
    """The same cutting repairs for each other answer, so that the cards compare finished drawings.

    An answer whose repairs would draw one already kept stays as it was screened: it was picked for its difference."""
    original, kept = context["original"], [main]
    for index, item in enumerate(others, 2):
        allowed = max(admitted_mm, item["screen_mm"] * (1 + min_gain))
        # The live preview follows the main path only.
        own = {
            **context,
            "stiff_peak": item["screen_mm"],
            "show": lambda *_: None,
            "label": f"solution-{index}-",
            "progress": lambda message, index=index: context["progress"](
                f"Solution {index}, {message[0].lower()}{message[1:]}"
            ),
        }
        report, geometry, steps, result = _repair(
            own, item["geometry"], item["steps"], allowed, max_rounds, base_analysis
        )
        if result is not None and not any(solutions.same_metal(geometry, other, original) for other in kept):
            item.update(geometry=geometry, steps=steps, screen_mm=result["max_displacement_mm"], repair=report)
        kept.append(item["geometry"])
    return others


def _repair(context, geometry, steps, allowed_mm, max_rounds, base_analysis):
    """Greedy repair of cutting findings. Each round ranks repairs by the cutting analysis
    alone, then screens the best ones and keeps the first whose deflection stays allowed."""
    original, settings, analyze = context["original"], context["settings"], context["analyze"]
    progress, runner, mesh = context["progress"], context["runner"], context["screen_mesh_mm"]
    with runner.phase("generation"):
        analysis = analyze(geometry)
    start_codes, score = finding_codes(analysis), badness(analysis)
    rounds, stop, result = [], "max_rounds", None
    # Last state that cleared a finding: later rounds that only shrink a threshold excess
    # are dropped at the end, so the drawing never changes without a finding lifted.
    kept = {"steps": steps, "geometry": geometry, "analysis": analysis, "result": None, "round": 0}
    for index in range(1, max_rounds + 1):
        if score[:2] == (0, 0):
            stop = "resolved"
            break
        if len(steps) >= MAX_STEPS:
            break
        before_codes = finding_codes(analysis)
        progress(f"Correction {index} : {', '.join(before_codes)}")
        records, ranked = [], []
        with runner.phase("generation"):
            before_counts = _void_counts(geometry, settings)
            analyzed_by_sig = {}
            for n, step in enumerate(repair_candidates(geometry, analysis, settings), 1):
                label = f"{context.get('label', '')}correction-{index}-candidat-{n}"
                entry = {
                    "label": label,
                    "description": describe(step),
                    "step": step,
                    "status": "rejected",
                    "reason": None,
                    "findings_after": None,
                    "max_displacement_mm": None,
                    "added_area_mm2": None,
                }
                records.append(entry)
                if step in steps:
                    # Closings and offsets are nearly idempotent: a repeat only adds rounding noise.
                    entry["reason"] = "Correction déjà appliquée."
                    continue
                if too_long := solutions.over_long(step, context["max_bridge_length_mm"]):
                    entry["reason"] = too_long
                    continue
                try:
                    changed = apply_steps(
                        original, validate_steps(steps + [step], settings), settings, context["preserved"]
                    )
                except (InputError, ValueError, shapely.errors.GEOSException) as exc:
                    entry["reason"] = f"Géométrie impossible : {exc}"
                    continue
                entry["added_area_mm2"] = round(changed.difference(geometry).area, 3)
                reason = check_change(
                    geometry,
                    changed,
                    settings,
                    context["preserved"],
                    allowed_fills=int(step["kind"] == "fill"),
                    _before_counts=before_counts,
                )
                budget = context["budget_g"]
                if reason is None and budget is not None:
                    if changed.difference(original).area * context["kg_per_mm2"] * 1000 > budget:
                        reason = f"Ajout de métal au-delà de {budget:g} g."
                if reason is None:
                    sig = metal_signature(changed)
                    after = analyzed_by_sig.get(sig)
                    if after is None:
                        after = analyze(changed)
                        analyzed_by_sig[sig] = after
                    entry["findings_after"] = finding_codes(after)
                    counts, before = Counter(entry["findings_after"]), Counter(before_codes)
                    new = sorted(code for code in counts if counts[code] > before[code])
                    if new:
                        reason = "Nouveaux constats de découpe : " + ", ".join(new)
                    elif badness(after) >= score:
                        reason = "N’améliore pas les constats de découpe."
                    else:
                        ranked.append((badness(after), entry["added_area_mm2"], n, step, changed, after, entry))
                if reason:
                    entry["reason"] = reason
        ranked.sort(key=lambda item: item[:3])
        accepted = None
        batch = ranked[:REPAIR_CHECKS]
        if batch:
            progress(f"Correction {index} : vérification de la flèche pour {len(batch)} candidat(s)")
            outcomes = runner.batch([(item[4], item[6]["label"]) for item in batch], mesh, "repair_screening")
            for item, (outcome, error) in zip(batch, outcomes):
                entry = item[6]
                if error is not None:
                    entry.update(status="failed", reason=str(error))
                    continue
                entry.update(status="screened", max_displacement_mm=outcome["max_displacement_mm"])
                if outcome["max_displacement_mm"] > allowed_mm:
                    entry["reason"] = f"Flèche {outcome['max_displacement_mm']:.4f} mm au-delà de {allowed_mm:.4f} mm."
                elif accepted is None:
                    accepted, steps, geometry, analysis, result = (
                        entry["label"],
                        steps + [item[3]],
                        item[4],
                        item[5],
                        outcome,
                    )
                    score = badness(analysis)
                    context["show"](geometry, steps, outcome["max_displacement_mm"])
        for item in ranked[len(batch) :]:
            item[6].update(status="checked", reason="Moins de constats corrigés que les candidats vérifiés.")
        rounds.append(
            {
                "round": index,
                "findings_before": before_codes,
                "findings_after": finding_codes(analysis),
                "candidates": records,
                "accepted": accepted,
            }
        )
        if accepted is None:
            stop = "no_improvement"
            break
        progress(
            f"Correction {index} : {describe(steps[-1])} → {', '.join(finding_codes(analysis)) or 'aucun constat'}"
        )
        if len(_findings(analysis)) < len(_findings(kept["analysis"])):
            kept = {"steps": steps, "geometry": geometry, "analysis": analysis, "result": result, "round": index}
    else:
        if score[:2] == (0, 0):
            stop = "resolved"
    trimmed = [r["round"] for r in rounds if r["accepted"] and r["round"] > kept["round"]]
    if trimmed:
        steps, geometry, analysis, result = kept["steps"], kept["geometry"], kept["analysis"], kept["result"]
        progress(
            "Corrections annulées, aucun constat levé : "
            + ", ".join(str(n) for n in trimmed)
            + " (le dessin n’est pas modifié sans bénéfice)"
        )
        context["show"](geometry, steps, result["max_displacement_mm"] if result else context["stiff_peak"])
    report = {
        "allowed_mm": allowed_mm,
        "findings_source": finding_codes(base_analysis),
        "findings_before": start_codes,
        "findings_after": finding_codes(analysis),
        "rounds": rounds,
        "stop_reason": stop,
        "trimmed_rounds": trimmed,
    }
    return report, geometry, steps, result


# --------------------------------------------------------------- solver adapter


def mechanical_solver(case, work, solver="calculix", store=None):
    """Solve a geometry with the project's mechanical case on a given uniform mesh.

    The solver sees ``model_geometry(geometry)``. Screening runs live in a temporary folder
    inside ``work`` (not the system temporary folder, often small); only their run.json is
    kept. Verification runs (labels starting with ``verification``) keep their record,
    report, samples and geometry under ``work``; their decks, mesh and full field, which a
    rerun of ``case.json`` regenerates, are removed and listed in ``pruned.json``.
    ``store`` gives back the complete screening runs of an interrupted search."""
    from .mechanical import run_case

    work = Path(work)

    def solve(geometry, mesh_mm, label):
        started = time.perf_counter()
        keep = label.startswith("verification")
        holder = None if keep else tempfile.TemporaryDirectory(prefix="criblage-", dir=work)
        directory = (work / label) if keep else Path(holder.name) / label
        try:
            if keep and directory.exists():
                # The same run, stopped for lack of resources and repeated alone.
                shutil.rmtree(directory)
            directory.mkdir(parents=True)
            source = directory / "source.wkt"
            model = model_geometry(geometry)
            source.write_text(model.wkt)
            mesh = search_mesh(case.mesh, mesh_mm)
            run_of = replace(
                case,
                name=f"{case.name} — {label}",
                source="source.wkt",
                source_sha256=file_digest(source),
                mesh=mesh,
            )
            key = None if keep or store is None else store.key(run_of)
            previous = store.load(key) if key else None
            if previous:
                result, run_record = previous
                (work / "criblage").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(run_record, work / "criblage" / f"{label}.run.json")
                area = float(model.symmetric_difference(geometry).area)
                summary = {**result["summary"], "label": label, "model_area_change_mm2": area, "reused": True}
                return {**result, "summary": summary}
            write_json(directory / "case.json", run_of.to_dict())
            record = run_case(directory / "case.json", solver, directory / "run")
            if not keep:
                (work / "criblage").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(directory / "run" / "run.json", work / "criblage" / f"{label}.run.json")
            if record["execution_status"] != "completed":
                message = f"Calcul {label} : {record.get('reason', record['execution_status'])}"
                resource = _missing_resource(record)
                raise RunResourceError(message, resource) if resource else InputError(message)
            results = record.get("results") or {}
            if record["numerical_status"] != "satisfactory" or not results.get("balance", {}).get("passed"):
                raise InputError(f"Calcul {label} : vérification numérique insuffisante.")
            fields = read_json(directory / "run" / "fields.json")
            mesh_rel = (record.get("artifacts") or {}).get("mesh")
            mesh_path = (directory / "run" / mesh_rel) if mesh_rel else (directory / "run" / "mesh.json")
            mesh_data = read_json(mesh_path) if mesh_path.is_file() else None
            sensitivity = extract_sensitivity(
                fields,
                mesh_data,
                height_mm=case.height_mm,
                thickness_mm=case.thickness_mm,
                e_mpa=case.material.E_MPa,
                poisson=case.material.poisson,
                solver=solver,
            )
            keys = list(fields["displacements_mm"])
            nodes = np.array([fields["nodes_mm"][k][:2] for k in keys], dtype=float)
            nodes[:, 1] = case.height_mm - nodes[:, 1]
            uz = np.array([fields["displacements_mm"][k][2] for k in keys], dtype=float)
            summary = {
                "label": label,
                "mesh_mm": float(mesh_mm),
                "max_displacement_mm": results["max_displacement_mm"],
                "mass_kg": results.get("mass_kg"),
                "run_sha256": file_digest(directory / "run" / "run.json"),
                "directory": str(directory.relative_to(work.parent.parent)) if keep else None,
                "model_simplify_mm": MODEL_SIMPLIFY_MM,
                "model_area_change_mm2": float(model.symmetric_difference(geometry).area),
                "triangles": (record.get("mesh") or {}).get("triangles"),
            }
            if keep:
                summary["pruned_bytes"] = _prune(directory / "run")
            result = {
                "max_displacement_mm": float(results["max_displacement_mm"]),
                "nodes": nodes,
                "uz": uz,
                "summary": summary,
                "timings": _run_timings(record, time.perf_counter() - started),
                **({"sensitivity": sensitivity} if sensitivity is not None else {}),
            }
            if key and record.get("engine_files_match_loaded"):
                store.save(key, result, directory / "run" / "run.json")
            return result
        finally:
            if holder is not None:
                holder.cleanup()

    return solve


def _missing_resource(record):
    """"memory" or "time" when the machine stopped the run, None when its result is at fault."""
    run = record.get("solver_execution") or {}
    if run.get("container_return_code") == 137 or run.get("resource_failure"):
        return "memory"
    return "time" if record["execution_status"] == "timed_out" else None


def _run_timings(record, total):
    """Seconds of one run by step; ``files`` is the rest: decks, controls, records and copies."""
    known = record.get("timings") or {}
    steps = {name: float(known.get(f"{key}_seconds") or 0) for name, key in RUN_STEPS.items()}
    return {**steps, "files": max(0.0, total - sum(steps.values()))}


RUN_STEPS = {"meshing": "mesh", "solving": "solver", "reading": "extraction"}

PRUNED = ("decks", "fields.json", "mesh-attempt-*")


def _prune(run):
    """Remove the regenerable solver files of a kept run; return the bytes freed."""
    removed = []
    for pattern in PRUNED:
        for path in sorted(run.glob(pattern)):
            files = [path] if path.is_file() else [f for f in path.rglob("*") if f.is_file()]
            size = sum(f.stat().st_size for f in files)
            removed.append({"path": path.name, "bytes": size})
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    write_json(
        run / "pruned.json",
        {
            "removed": removed,
            "reason": "Fichiers du solveur régénérables en relançant case.json ; run.json et manifest.json gardent leurs empreintes.",
        },
    )
    return sum(item["bytes"] for item in removed)


# ----------------------------------------------------------------- project entry


def _parameters(steps, coords):
    return {"steps": steps, **({"preserved_zones": coords} if coords else {})}


def _propose_others(context, found, report):
    """One ordinary proposal for each other answer calculated; a failed one keeps its reason instead."""
    from . import corrections

    kg_per_mm2 = context["settings"].thickness_mm * context["settings"].density_kg_m3 * 1e-9
    for item in found["others"]:
        item["proposal"] = None
        if item["error"] is not None:
            continue
        added = solutions.measure(context["original"], item["geometry"], item["steps"], kg_per_mm2)
        finest = min(item["verification"], key=lambda check: check["mesh_mm"])
        own = {
            **{key: value for key, value in report.items() if key != "repair"},
            "rounds": [],
            "final_screen_mm": item["screen_mm"],
            "verification": item["verification"],
            "meets_target": None if report["target_mm"] is None else finest["final_mm"] <= report["target_mm"],
            "added_area_mm2": added["added_area_mm2"],
            "added_mass_g": added["added_mass_g"],
            **({"repair": item["repair"]} if item.get("repair") else {}),
        }
        try:
            item["proposal"] = corrections._propose(
                context["root"],
                context["panel"],
                "reinforcement_set",
                _parameters(item["steps"], context["coords"]),
                extra={"reinforcement_search": own},
            )
        except InputError as error:
            item["error"] = str(error)
        else:
            context["written"].append(item["proposal"]["id"])
    return found["others"]


def _solutions(context, found, others, target_mm, max_bridge_length_mm):
    """What each answer costs and brings, the names it earns, and why one would be set aside."""
    settings, original = context["settings"], context["original"]
    kg_per_mm2 = settings.thickness_mm * settings.density_kg_m3 * 1e-9
    before = context["analyze"](original)
    base = Counter(finding_codes(before))
    main = {"steps": found["steps"], "geometry": found["geometry"], "error": None, "proposal": None}
    main["verification"] = found["report"]["verification"]
    records = []
    for index, item in enumerate([main, *others], 1):
        calculated = item["error"] is None
        finest = min(item["verification"], key=lambda check: check["mesh_mm"]) if calculated else None
        after = item["proposal"]["after"] if item["proposal"] else context["analyze"](item["geometry"])
        codes = Counter(finding_codes(after))
        records.append(
            {
                "name": f"solution-{index}",
                "status": "calculated" if calculated else "to_calculate",
                "reason": item["error"],
                # The first is this very proposal, whose identifier is not known yet.
                "proposal_id": item["proposal"]["id"] if item["proposal"] else None,
                "steps": item["steps"],
                "descriptions": [describe(step) for step in item["steps"]],
                "deflection_mm": finest["final_mm"] if finest else None,
                "improvement_percent": finest["improvement_percent"] if finest else None,
                "mesh_mm": finest["mesh_mm"] if finest else None,
                "checked_meshes": len(item["verification"]),
                **solutions.measure(original, item["geometry"], item["steps"], kg_per_mm2),
                "mass_kg": round(item["geometry"].area * kg_per_mm2, 4),
                "findings": sorted(codes.elements()),
                "new_findings": sorted(code for code in codes if codes[code] > base[code]),
            }
        )
    handling = ((before.get("metrics") or {}).get("flatness") or {}).get("handling_limit_kg")
    return solutions.rank(
        solutions.name_roles(records),
        target_mm=target_mm,
        max_bridge_length_mm=max_bridge_length_mm,
        handling_limit_kg=handling,
        base_mass_kg=original.area * kg_per_mm2,
    )


def search_project(
    root,
    panel,
    *,
    target_mm=None,
    max_rounds=3,
    candidates_per_round=6,
    screen_mesh_mm=6.0,
    verify_mesh_mm=3.0,
    confirm_mesh_mm=None,
    preserved_zones=None,
    max_added_mass_g=None,
    max_bridge_length_mm=None,
    solver="calculix",
    parallel=3,
    repair_findings=True,
    emit=lambda data: None,
    solver_factory=None,
):
    """Search reinforcements for one analysed panel and write one proposal (not applied)."""
    from . import corrections, projects
    from .cutting_workflow import prepare_project_analysis
    from .review_journal import _safe

    if solver not in ("calculix", "aster"):
        raise InputError("Solveur inconnu")
    if type(repair_findings) is not bool:
        raise InputError("repair_findings : booléen requis.")
    if type(max_rounds) is not int or not 1 <= max_rounds <= 6:
        raise InputError("Nombre de tours : entier de 1 à 6.")
    if type(candidates_per_round) is not int or not 1 <= candidates_per_round <= 12:
        raise InputError("Candidats par tour : entier de 1 à 12.")
    requested = {
        "screen": number(screen_mesh_mm, "maille de criblage", 2.0, 20.0),
        "verify": number(verify_mesh_mm, "maille de vérification", 1.0, 20.0),
    }
    if confirm_mesh_mm is not None:
        confirm = number(confirm_mesh_mm, "maille de confirmation", 1.0, 20.0)
        if confirm != requested["verify"]:
            requested["confirm"] = confirm
    target = None if target_mm is None else number(target_mm, "flèche visée", 1e-6, 1e4)
    budget = None if max_added_mass_g is None else number(max_added_mass_g, "masse ajoutée maximale", 0.1, 1e5)
    longest = solutions.check_limit(max_bridge_length_mm)

    with projects.project_writer(root):
        built = projects.build_case(root, panel)
        root = built["root"]
        settings = strict(Settings, built["settings"])
        geometry = wkt.loads(Path(built["source"]).read_text())
        coords, preserved = corrections._preserved_rects(preserved_zones, settings)
        prepared = prepare_project_analysis(root, settings)
        brief = prepared.brief
        corrections.check_zone_conflicts(geometry, preserved, brief["spec"].get("protected_zones") if brief else None)
        identifier = "reinforcement-search-" + uuid.uuid4().hex[:12]
        work = _safe(root, "calculations/" + identifier)
        work.mkdir(parents=True)
        written = []
        try:
            store = None if solver_factory else ResumeStore(root / "calculations" / RESUME_FOLDER, solver)
            # Coarser meshes on a large panel, measured and announced before any calculation.
            case = built["case"]
            started = time.perf_counter()
            emit({"stage": "search_reinforcements", "message": "Choix des mailles d’après le format et la mémoire du calcul"})
            try:
                plan = mesh_plan(
                    float(geometry.area),
                    requested,
                    case.mesh.max_triangles,
                    case.resources.memory_mb,
                    count=None if solver_factory else mesh_counter(case, geometry, work),
                )
                planning = time.perf_counter() - started
            except InputError:
                shutil.rmtree(work, ignore_errors=True)
                raise
            for item in plan["adjustments"]:
                emit({"stage": "search_reinforcements", "message": item["message"]})
            meshes = [plan["used_mm"]["verify"]] + ([plan["used_mm"]["confirm"]] if "confirm" in plan["used_mm"] else [])
            solve = solver_factory(case, work, solver) if solver_factory else mechanical_solver(case, work, solver, store)
            limit = case.resources.memory_mb

            def run_mb(mesh_mm):
                triangles = plan["measured_triangles"].get(f"{mesh_mm:g}")
                return run_memory_mb(triangles, limit, MB_PER_THOUSAND_TRIANGLES)

            def show(best):
                """The best screened geometry so far. It has no proposal: nothing can apply it."""
                preview = None
                if best is not None:
                    changed = best.pop("geometry")
                    with tempfile.TemporaryDirectory() as folder:
                        size = settings.panel_width_mm, settings.panel_height_mm
                        svg = write_svg(Path(folder) / "preview.svg", changed, *size)
                    preview = {
                        **best,
                        "purpose": "screening_not_verified",
                        "panel": panel,
                        "base_revision": built["revision"]["id"],
                        "mesh_mm": plan["used_mm"]["screen"],
                        "after": prepared.analyze(changed),
                        "preview_svg": svg,
                        **corrections.difference_layers(geometry, changed, settings),
                    }
                message = "Meilleure piste provisoire affichée" if preview else "Aucune piste retenue : dessin d’origine affiché"
                emit({"stage": "search_reinforcements", "message": message, "search_preview": preview})

            try:
                found = search(
                    geometry,
                    settings,
                    solve,
                    analyze=prepared.analyze,
                    target_mm=target,
                    max_rounds=max_rounds,
                    candidates_per_round=candidates_per_round,
                    screen_mesh_mm=plan["used_mm"]["screen"],
                    verify_meshes_mm=meshes,
                    preserved=preserved,
                    max_added_mass_g=budget,
                    max_bridge_length_mm=longest,
                    parallel=parallel,
                    capacity=None if solver_factory else Capacity(run_mb, case.resources.cpus),
                    repair=repair_findings,
                    progress=lambda message: emit({"stage": "search_reinforcements", "message": message}),
                    show=show,
                )
            except InputError as error:
                if error.code == "search_memory" and not any(work.iterdir()):
                    shutil.rmtree(work, ignore_errors=True)
                if store and error.code != "search_memory" and not isinstance(error, RunResourceError):
                    store.clear()  # The search has given its answer: nothing is left to resume.
                raise
            report = {
                **found["report"],
                "mesh_plan": plan,
                "solver": solver,
                "reused_runs": store.reused if store else 0,
                "work_directory": str(work.relative_to(root)),
            }
            report["timings"]["wall_seconds"]["mesh_planning"] = round(planning, 3)
            writing = time.perf_counter()
            context = {
                "root": root,
                "panel": panel,
                "coords": coords,
                "original": geometry,
                "settings": settings,
                "analyze": prepared.analyze,
                "written": written,
            }
            others = _propose_others(context, found, report)
            report["solutions"] = _solutions(context, found, others, target, longest)
            write_json(work / "search.json", {**report, "steps": found["steps"]})
            proposal = corrections._propose(
                root,
                panel,
                "reinforcement_set",
                _parameters(found["steps"], coords),
                extra={"reinforcement_search": report},
            )
            written.append(proposal["id"])
            # The proposal cannot hold the time taken to write itself.
            write_json(
                work / "timings.json",
                {
                    "schema_version": 1,
                    **report["timings"],
                    "writing_seconds": round(time.perf_counter() - writing, 3),
                    "total_seconds": round(time.perf_counter() - started, 3),
                },
            )
            if store:
                store.clear()
            kept = [item["proposal"] for item in others if item["proposal"]]
            return {**proposal, **({"alternatives": kept} if kept else {})}
        except BaseException as error:
            # The answers of one search stand or fall together: no proposal of an unfinished one.
            for identifier in written:
                shutil.rmtree(_safe(root, "proposals/" + identifier), ignore_errors=True)
            if not isinstance(error, KeyboardInterrupt):
                raise
            # Abandoned: only the resume folder keeps the complete runs. Neither a partial record
            # nor a proposal nobody has seen stays behind.
            shutil.rmtree(work, ignore_errors=True)
            raise
