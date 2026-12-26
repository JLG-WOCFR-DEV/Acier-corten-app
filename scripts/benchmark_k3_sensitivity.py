"""Head-to-head CalculiX benchmark for Roadmap K3 (sensitivity-guided vs baseline search).

Compares ``sensitivity_guided=False`` (displacement-only baseline) against
``sensitivity_guided=True`` (strain-energy sensitivity from extracted CalculiX stresses)
on identical panels, identical mesh sizes, identical ``max_rounds`` and identical
``candidates_per_round`` (equal calculation budget).

Run from repository root with ``PYTHONPATH=.:src .venv/bin/python scripts/benchmark_k3_sensitivity.py``.
Requires the local CalculiX image (``oxypanel-calculix:2.20``).
"""

import argparse
import json
import tempfile
from pathlib import Path

from oxypanel import conformance, reinforcement_search as rs
from oxypanel.cutting_workflow import check_svg
from oxypanel.mechanical_case import MechanicalCase, file_digest, read_json
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg

BENCH = Path("benchmarks/claustras-oxymax")
CAMPAIGN = BENCH / "raster/comparatif-hybride"
CASE_TEMPLATE = BENCH / "raster/treillis-physique-2026-11-25/physique/cas/corrige/maille-3.json"
SPEC = conformance.default_spec()

SCENARIOS = [
    {
        "id": "feuille-fin-local",
        "svg": BENCH / "feuille-fin.svg",
        "max_bridge_length_mm": 20.0,
        "max_rounds": 1,
        "candidates_per_round": 6,
    },
    {
        "id": "03-feuillage-local",
        "svg": CAMPAIGN / "chatgpt-03/feuillage.svg",
        "max_bridge_length_mm": 25.0,
        "max_rounds": 1,
        "candidates_per_round": 6,
    },
    {
        "id": "03-feuillage-libre",
        "svg": CAMPAIGN / "chatgpt-03/feuillage.svg",
        "max_bridge_length_mm": None,
        "max_rounds": 1,
        "candidates_per_round": 6,
    },
    {
        "id": "bambou-libre",
        "svg": CAMPAIGN / "chatgpt-01/bambou.svg",
        "max_bridge_length_mm": None,
        "max_rounds": 1,
        "candidates_per_round": 6,
    },
    {
        "id": "ramures-libre",
        "svg": CAMPAIGN / "chatgpt-02/ramures.svg",
        "max_bridge_length_mm": None,
        "max_rounds": 1,
        "candidates_per_round": 6,
    },
]


def _analyze_factory(settings):
    def analyze(geometry):
        with tempfile.TemporaryDirectory() as tmp:
            svg_text = rs.write_svg(Path(tmp) / "p.svg", geometry, settings.panel_width_mm, settings.panel_height_mm)
        return check_svg(svg_text, SPEC)

    return analyze


def _run_one(scenario, mode, *, screen_mesh_mm, verify_mesh_mm, parallel, bridge_weight=0.0):
    settings = Settings(
        panel_width_mm=400.0,
        panel_height_mm=400.0,
        thickness_mm=3.0,
        ligament_alert_mm=SPEC["bridge_mm"],
        hole_alert_mm=SPEC["hole_mm"],
        tolerance_mm=SPEC["tolerance_mm"],
    )
    svg_path = scenario["svg"]
    geometry = read_svg(svg_path, 400.0, 400.0, SPEC["tolerance_mm"])
    template = read_json(CASE_TEMPLATE)
    case_dict = {
        **template,
        "name": f"K3 {scenario['id']} ({mode})",
        "width_mm": 400.0,
        "height_mm": 400.0,
        "thickness_mm": 3.0,
    }
    case = MechanicalCase.from_dict(case_dict)
    analyze = _analyze_factory(settings)
    calls = []

    with tempfile.TemporaryDirectory(prefix=f"k3-{scenario['id']}-{mode}-") as work_dir:
        base_solve = rs.mechanical_solver(case, Path(work_dir), solver="calculix")
        meta = {"sens_source": None, "top_region": None}

        def counting_solve(geom, mesh_mm, label):
            calls.append({"label": label, "mesh_mm": mesh_mm})
            res = base_solve(geom, mesh_mm, label)
            if label == "reference" and res.get("sensitivity"):
                sens = res["sensitivity"]
                meta["sens_source"] = sens.get("source")
                ranked = rs.rank_sensitivity_regions(sens["points"], sens["energy"], limit=1)
                meta["top_region"] = ranked[0] if ranked else None
            return res

        try:
            found = rs.search(
                geometry,
                settings,
                counting_solve,
                analyze=analyze,
                max_rounds=scenario["max_rounds"],
                candidates_per_round=scenario["candidates_per_round"],
                screen_mesh_mm=screen_mesh_mm,
                verify_meshes_mm=(verify_mesh_mm,),
                max_bridge_length_mm=scenario["max_bridge_length_mm"],
                parallel=parallel,
                repair=False,
                alternatives=False,
                sensitivity_guided=(mode == "sensitivity"),
                bridge_sensitivity_weight=bridge_weight if mode == "sensitivity" else 0.0,
            )
            ver = found["report"]["verification"][0]
            return {
                "status": "ok",
                "solver_calls": len(calls),
                "screen_calls": sum(1 for c in calls if not c["label"].startswith("verification")),
                "baseline_verify_mm": round(ver["baseline_mm"], 6),
                "final_verify_mm": round(ver["final_mm"], 6),
                "improvement_percent": round(ver["improvement_percent"], 3),
                "added_mass_g": found["report"]["added_mass_g"],
                "steps": [rs.describe(s) for s in found["steps"]],
                "stop_reason": found["report"]["stop_reason"],
                **meta,
            }
        except InputError as exc:
            return {
                "status": "no_gain",
                "reason": str(exc),
                "solver_calls": len(calls),
                "screen_calls": sum(1 for c in calls if not c["label"].startswith("verification")),
                **meta,
            }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screen", type=float, default=8.0)
    parser.add_argument("--verify", type=float, default=4.0)
    parser.add_argument("--parallel", type=int, default=3)
    parser.add_argument("--bridge-weight", type=float, default=0.0)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    rows = []
    for sc in SCENARIOS:
        print(f"=== {sc['id']} ({sc['svg'].name}) ===", flush=True)
        base = _run_one(sc, "baseline", screen_mesh_mm=args.screen, verify_mesh_mm=args.verify, parallel=args.parallel)
        print("  baseline   :", base, flush=True)
        sens = _run_one(
            sc,
            "sensitivity",
            screen_mesh_mm=args.screen,
            verify_mesh_mm=args.verify,
            parallel=args.parallel,
            bridge_weight=args.bridge_weight,
        )
        print("  sensitivity:", sens, flush=True)
        rows.append({"scenario": sc["id"], "svg": str(sc["svg"]), "sha256": file_digest(sc["svg"]), "baseline": base, "sensitivity": sens})

    summary = {
        "screen_mesh_mm": args.screen,
        "verify_mesh_mm": args.verify,
        "bridge_weight": args.bridge_weight,
        "results": rows,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print("\n=== SUMMARY ===")
    for r in rows:
        b, s = r["baseline"], r["sensitivity"]
        b_mm = b.get("final_verify_mm", "no_gain")
        s_mm = s.get("final_verify_mm", "no_gain")
        print(f"{r['scenario']:20s} | base={b_mm} (calls={b['screen_calls']}) | sens={s_mm} (calls={s['screen_calls']})")


if __name__ == "__main__":
    main()
