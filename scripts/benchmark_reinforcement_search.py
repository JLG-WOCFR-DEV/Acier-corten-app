"""Run the automated reinforcement search on the bench panels.

The default group is bambou and 02-ramures. ``--group reprises`` runs the five ChatGPT
draws that still failed after the deterministic correction of the hybrid comparison
and were handed to the ChatGPT Image and ComfyUI retouches, with the comparative
limit of each motif as target.

Each panel goes through the application path: a new project from the bench SVG, the
bench mechanical case (400 x 400 x 3 mm, simple perimeter support, self-weight), the
project analysis, then ``reinforcement_search.search_project``. Run from the repository
root with PYTHONPATH=src. Requires the local CalculiX image.
"""

import argparse
import json
from pathlib import Path

from shapely import wkt

from oxypanel import conformance, dxf, projects, reinforcement_search
from oxypanel.cutting_workflow import check_svg
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.model import InputError
from oxypanel.svg import read_svg

RASTER = Path("benchmarks/claustras-oxymax/raster")
CAMPAIGN = RASTER / "comparatif-hybride"
CASE_TEMPLATE = RASTER / "treillis-physique-2026-11-25/physique/cas/corrige/maille-3.json"
LIMITS = read_json(CAMPAIGN / "resultats.json")["limites_comparatives_mm"]
PANELS = {
    "bambou": {
        "svg": CAMPAIGN / "chatgpt-01/bambou.svg",
        "sha256": "1219e9af3c090c4b6bde6744a975c62300df7ef9245e805c2fe4a21e2b399764",
        # Manual rib (treillis-physique/bambou-renforce): 0.2791 mm at 3 mm mesh.
        "manual_mm": 0.2791,
        "target_mm": 0.2791,
    },
    "ramures": {
        "svg": CAMPAIGN / "chatgpt-02/ramures.svg",
        "sha256": "c734bc55a5310c87438eeccc0d0c0c983b2b11d39b4853b03ee69e59f48593d2",
        # Manual local joints (reinsertion-vectorielle/ramures-locales): 0.09553 mm.
        "manual_mm": 0.09553,
        "target_mm": LIMITS["ramures"],
    },
}
# Draws still failing after the deterministic correction (comparatif-hybride/bilan.md, retouches).
REPRISES = {
    "02-bambou": "34f5db5c761f472aa8296e90fc12eaf7e1f2c8cbab23ff0ea73b6dc599f9bf3d",
    "02-feuillage": "6ee599853f26457eeac0433a9039c40b8b36088d7f25fd73d181c3f18b254c6a",
    "03-bambou": "83fb98220f03a8b17680183327709edc9f936632ab0d75c812a326f4154a2e67",
    "03-feuillage": "10606b4ca79a097117dcb32f0766aad7f29be6488785296fd30b877d92f66c05",
    "03-ramures": "98293fd87f6a7116edf6bdd0bad72a33cbc33130bd266246c7d3fdcd5856ac88",
}
for _key, _sha in REPRISES.items():
    _draw, _motif = _key.split("-")
    PANELS[_key] = {
        "svg": CAMPAIGN / f"chatgpt-{_draw}/{_motif}.svg",
        "sha256": _sha,
        "manual_mm": None,
        "target_mm": LIMITS[_motif],
    }
GROUPS = {"initial": ("bambou", "ramures"), "reprises": tuple(REPRISES)}
SPEC = conformance.default_spec()


def _check(text):
    check = check_svg(text, SPEC)
    return {
        "constats": [item["code"] for item in check["findings"]],
        "ajour_pct": check["metrics"]["open_area_percent"],
        "densite_max_m_par_m2": check["metrics"]["flatness"]["max_local_cut_density_m_per_m2"],
    }


def project_for(name, destination, label=None):
    panel = PANELS[name]
    if file_digest(panel["svg"]) != panel["sha256"]:
        raise ValueError(f"Le tracé source {name} a changé.")
    template = read_json(CASE_TEMPLATE)
    settings = {
        "panel_width_mm": 400.0,
        "panel_height_mm": 400.0,
        "thickness_mm": 3.0,
        "ligament_alert_mm": SPEC["bridge_mm"],
        "hole_alert_mm": SPEC["hole_mm"],
        "tolerance_mm": SPEC["tolerance_mm"],
    }
    root = destination / (label or name) / "projet"
    projects.new_project(root, panel["svg"], settings)
    project = projects.load(root)[1]
    mechanical = {
        **project["mechanical"],
        "support": template["support"],
        "loads": template["loads"],
        "material": template["material"],
        "mesh": template["mesh"],
        "resources": template["resources"],
    }
    projects.configure(root, project["settings"], mechanical, project["raster"])
    # The provisional Oxymax brief of the bench: the search filters with the same rules as check_svg.
    write_json(
        root / "cutting-brief.json",
        {
            "schema_version": 1,
            "kind": "CuttingBrief",
            "prompt": f"Banc de recherche automatique de renforts : {name}",
            "description": "Règles provisoires du banc, non confirmées par Oxymax.",
            "spec": SPEC,
            "source_sha256": panel["sha256"],
        },
    )
    projects.analyze_project(root)
    return root


def run(name, destination, *, confirm, rounds, parallel, reuse=False, target=None, label=None, longest=None):
    label = label or name
    target = PANELS[name]["target_mm"] if target is None else target
    root = destination / label / "projet"
    stored = sorted((root / "proposals").glob("*/proposal.json")) if reuse else []
    if stored:
        # Finish an interrupted report from the proposal already written by the search.
        (latest,) = stored[-1:]
        proposal = {**read_json(latest), "preview_svg": (latest.parent / "preview.svg").read_text()}
    else:
        root = project_for(name, destination, label)
        proposal = reinforcement_search.search_project(
            root,
            1,
            target_mm=target,
            max_rounds=rounds,
            max_bridge_length_mm=longest,
            confirm_mesh_mm=2.0 if confirm else None,
            parallel=parallel,
            emit=lambda data: print(f"[{name}] {data['message']}", flush=True),
        )
    folder = root / "proposals" / proposal["id"]
    geometry = wkt.loads((folder / "geometry.wkt").read_text())
    svg = destination / label / f"{name}-renforce.svg"
    svg.write_text(proposal["preview_svg"])
    reread = read_svg(svg, 400, 400, SPEC["tolerance_mm"])
    check = check_svg(svg.read_text(), SPEC)
    path = destination / label / f"{name}-renforce.dxf"
    dxf.write_dxf(path, reread, 400)
    comparison = dxf.compare(reread, dxf.read_dxf(path, 400), SPEC["tolerance_mm"])
    search = proposal["reinforcement_search"]
    summary = {
        "panneau": name,
        "source_sha256": PANELS[name]["sha256"],
        "cible_mm": search["target_mm"],
        "manuel_mm": PANELS[name]["manual_mm"],
        "etapes": proposal["parameters"]["steps"],
        "recherche": search,
        "ajout_mm2": proposal["added_metal_mm2"],
        "retrait_mm2": proposal["removed_metal_mm2"],
        "ecart_relu_mm2": reread.symmetric_difference(geometry).area,
        "controle_svg_source": _check(PANELS[name]["svg"].read_text()),
        "controle_svg": {
            "constats": check["findings"],
            "ajour_pct": check["metrics"]["open_area_percent"],
            "densite_max_m_par_m2": check["metrics"]["flatness"]["max_local_cut_density_m_per_m2"],
        },
        "relecture_dxf": comparison,
        "svg_sha256": file_digest(svg),
        "dxf_sha256": file_digest(path),
        "duree_s": search["elapsed_seconds"],
    }
    write_json(destination / label / "resultats.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--only", choices=sorted(PANELS))
    parser.add_argument("--group", choices=sorted(GROUPS), default="initial")
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--parallel", type=int, default=3)
    parser.add_argument("--confirm", action="store_true", help="also verify at 2 mm")
    parser.add_argument("--reuse", action="store_true", help="report from an existing proposal")
    parser.add_argument("--target", type=float, help="target deflection in mm instead of the bench default")
    parser.add_argument("--max-bridge", type=float, help="longest bridge allowed, in mm")
    parser.add_argument("--label", help="output folder name (with --only)")
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    if args.label and not args.only:
        parser.error("--label requires --only")
    for name in [args.only] if args.only else GROUPS[args.group]:
        try:
            result = run(
                name,
                args.destination,
                confirm=args.confirm,
                rounds=args.rounds,
                parallel=args.parallel,
                reuse=args.reuse,
                target=args.target,
                label=args.label,
                longest=args.max_bridge,
            )
        except (InputError, RuntimeError) as error:
            # A draw the search cannot handle is recorded, not skipped silently.
            failure = {"panneau": name, "source_sha256": PANELS[name]["sha256"], "echec": str(error)}
            write_json(args.destination / (args.label or name) / "resultats.json", failure)
            print(json.dumps(failure, ensure_ascii=False))
            continue
        print(json.dumps({k: result[k] for k in ("panneau", "cible_mm", "manuel_mm", "ajout_mm2")}, ensure_ascii=False))
        for item in result["recherche"]["verification"]:
            print(f"  maille {item['mesh_mm']:g} : {item['baseline_mm']:.5f} → {item['final_mm']:.5f} mm")
