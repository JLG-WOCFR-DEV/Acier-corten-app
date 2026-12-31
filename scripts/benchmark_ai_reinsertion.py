"""Replay the archived 25 November AI retouches with vector reinsertion (P1.5) instead of pixel recomposition.

The campaign in benchmarks/claustras-oxymax/raster/comparatif-hybride kept, for each of the six drawings still
failing after automatic conformance, the retouch mask and the raw ChatGPT Image and ComfyUI outputs of up to two
rounds. Pixel recomposition took the AI pixels inside the mask, the source pixels outside, and traced the whole image
again. Here the AI output is traced alone, its shape is kept only inside the mask polygon, the original vector
contours are reinserted outside it (oxypanel.ai_retouch.reinsert_outside_mask), and the same conformance pass,
cutting checks and CalculiX self-weight case follow. No image is generated: both arms use the same archived outputs.

Acceptance is the campaign's: no finding from the final cutting check, a satisfactory mesh and solve, a deflection
within the motif limit, and at most 1 % of the panel changed outside the mask both per round and from the original.
A second round runs only when the
first is refused; its AI image was made from the pixel result of round 1 and is composited onto the vector result of
round 1. Times measure tracing, reinsertion and conformance on this machine; image generation is not repeated.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np
from PIL import Image
import shapely
from shapely.geometry import box
from shapely.ops import unary_union

from oxypanel import ai_retouch, conformance
from oxypanel.cutting_workflow import check_svg
from oxypanel.mechanical import run_case
from oxypanel.mechanical_case import file_digest, read_json, write_json
from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg

CAMPAIGN = Path("benchmarks/claustras-oxymax/raster/comparatif-hybride")
CASE_TEMPLATE = Path("benchmarks/claustras-oxymax/raster/treillis-physique-2026-11-25/physique/cas/corrige/maille-3.json")
ENGINES = ("chatgpt", "comfy")
OUTSIDE_LIMIT_PERCENT = 1.0


def mask_zone(path, width_mm, height_mm):
    """White mask pixels as a polygon in panel millimetres, y down like the traced drawings."""
    pixels = np.asarray(Image.open(path).convert("L")) > 127
    sy, sx = height_mm / pixels.shape[0], width_mm / pixels.shape[1]
    boxes = []
    for row, line in enumerate(pixels):
        edges = np.diff(np.concatenate([[0], line.astype(np.int8), [0]]))
        for x0, x1 in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)):
            boxes.append(box(x0 * sx, row * sy, x1 * sx, (row + 1) * sy))
    # Snap the pixel staircase so later overlays with traced contours stay robust.
    return shapely.set_precision(unary_union(boxes).simplify(0.05), 0.001)


def deflection(geometry, name, folder):
    """Same CalculiX case as the campaign: 400 × 400 × 3 mm, gravity −Z, simply supported perimeter, 3 mm mesh."""
    folder.mkdir(parents=True)
    (folder / "source.wkt").write_text(geometry.wkt)
    case = read_json(CASE_TEMPLATE)
    case.update(name=name, source="source.wkt", source_sha256=file_digest(folder / "source.wkt"))
    write_json(folder / "case.json", case)
    start = monotonic()
    try:
        record = run_case(folder / "case.json", "calculix", folder / "run")
    except (InputError, ValueError) as error:
        return {"execution_status": "indeterminate", "reason": str(error), "fleche_mm": None,
                "secondes": round(monotonic() - start, 1)}
    results = record.get("results") or {}
    peak = results.get("max_displacement_mm")
    satisfactory = record.get("execution_status") == "completed" and record.get("numerical_status") == "satisfactory"
    return {
        "execution_status": record.get("execution_status"),
        "numerical_status": record.get("numerical_status"),
        "reason": record.get("reason"),
        "fleche_mm": peak if satisfactory else None,
        "secondes": round(monotonic() - start, 1),
    }


def evaluate(final, current, zone, spec, limit, name, folder, *, original):
    svg = conformance._write(final, spec)
    (folder / f"{name}.svg").write_text(svg)
    check = check_svg(svg, spec)
    # Measure and chain the drawing as written to disk, as a project would hold it.
    final = read_svg(folder / f"{name}.svg", spec["width_mm"], spec["height_mm"], spec["tolerance_mm"])
    panel = spec["width_mm"] * spec["height_mm"]
    delta = final.symmetric_difference(current)
    outside = 100 * delta.difference(zone).area / panel
    inside = 100 * delta.intersection(zone).area / panel
    # A quiet second round must not hide an excessive change made by the first.
    cumulative = (
        outside if current is original else 100 * final.symmetric_difference(original).difference(zone).area / panel
    )
    mechanics = deflection(final, name, folder / f"{name}-calcul")
    findings = sorted({f["code"] for f in check["findings"]})
    reasons = []
    if findings:
        reasons.append(", ".join(findings))
    if outside > OUTSIDE_LIMIT_PERCENT:
        reasons.append("retouche hors masque")
    elif cumulative > OUTSIDE_LIMIT_PERCENT:
        reasons.append("retouche hors masque depuis l’original")
    if mechanics["fleche_mm"] is None:
        reasons.append(mechanics.get("reason") or "calcul indéterminé")
    elif mechanics["fleche_mm"] > limit:
        reasons.append("flèche")
    return final, {
        "constats": findings,
        "hors_masque_pct": round(outside, 3),
        "hors_masque_depuis_original_pct": round(cumulative, 3),
        "dans_masque_pct": round(inside, 3),
        "ajour_pct": round(100 - 100 * final.area / panel, 2),
        "fleche_mm": mechanics["fleche_mm"],
        "limite_mm": limit,
        "calcul": mechanics,
        "svg_sha256": file_digest(folder / f"{name}.svg"),
        "admis": not reasons,
        "motif_refus": reasons,
    }


def replay(drawing, engine, campaign, spec, settings, out):
    draw, motif = drawing.split("-")
    folder = CAMPAIGN / "reprises" / drawing
    original = read_svg(CAMPAIGN / f"chatgpt-{draw}" / f"{motif}.svg", spec["width_mm"], spec["height_mm"],
                        spec["tolerance_mm"])
    zone = mask_zone(folder / "masque.png", spec["width_mm"], spec["height_mm"])
    limit = campaign["limites_comparatives_mm"][motif]
    rounds, current = [], original
    for tour in (1, 2):
        image = folder / f"{engine}-{tour}.png"
        if not image.is_file():
            break
        start = monotonic()
        try:
            with TemporaryDirectory(prefix="acier-reinsertion-") as scratch:
                retouched, vectorization = ai_retouch._load_retouched_geometry(image, settings, Path(scratch))
            composited, info = ai_retouch.reinsert_outside_mask(
                current, retouched, settings, None, zone_geometry=zone, border_mm=spec["border_mm"]
            )
            reinsert_seconds = monotonic() - start
            final, _, _, report = conformance.conform_geometry(composited, spec)
        except InputError as error:
            # A refused recomposition is a failed round, as in the campaign, not a crash of the bench.
            rounds.append({"tour": tour, "image": image.name, "image_sha256": file_digest(image), "admis": False,
                           "motif_refus": [f"recomposition refusée : {error}"],
                           "secondes": round(monotonic() - start, 2)})
            continue
        conform_seconds = monotonic() - start - reinsert_seconds
        final, evaluation = evaluate(
            final, current, zone, spec, limit, f"{drawing}-{engine}-{tour}", out, original=original
        )
        row = {
            "tour": tour,
            "image": image.name,
            "image_sha256": file_digest(image),
            "seuil_trace": vectorization["threshold"],
            "derive_ia_ecartee_hors_masque_pct": round(100 * info["discarded_outside_drift_mm2"] / (400 * 400), 3),
            "metal_nominal_retabli_mm2": round(info["nominal_restored_mm2"], 2),
            "metal_retabli_au_bord_du_masque_mm2": round(info["seam_restored_mm2"], 6),
            "constats_avant_conformite": report["before_codes"],
            "secondes_trace_et_reinsertion": round(reinsert_seconds, 2),
            "secondes_conformite": round(conform_seconds, 2),
            # Measured against the drawing given to the AI at this round, like the campaign.
            **evaluation,
        }
        rounds.append(row)
        if row["admis"]:
            break
        current = final
    return {"zone_masque_pct": round(100 * zone.area / (400 * 400), 3), "tours": rounds}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="new folder for the report, SVGs and solver runs")
    parser.add_argument("--only", nargs="*", help="drawings to replay, such as 02-bambou")
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=False)
    campaign = json.loads((CAMPAIGN / "resultats.json").read_text())
    spec = conformance.default_spec()
    settings = Settings(panel_width_mm=spec["width_mm"], panel_height_mm=spec["height_mm"])
    drawings = args.only or sorted(campaign["reprises_appariees"])
    report = {
        "schema_version": 1,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "spec": spec,
        "limite_hors_masque_pct": OUTSIDE_LIMIT_PERCENT,
        "implementation": {
            path: file_digest(Path(path))
            for path in ("src/oxypanel/ai_retouch.py", "src/oxypanel/conformance.py",
                         "src/oxypanel/cutting_workflow.py", "src/oxypanel/mechanical.py",
                         "scripts/benchmark_ai_reinsertion.py")
        },
        "references": {},
        "reprises": {},
    }
    for drawing in drawings:
        draw, motif = drawing.split("-")
        original = read_svg(CAMPAIGN / f"chatgpt-{draw}" / f"{motif}.svg", 400, 400, 0.15)
        reference = deflection(original, f"{drawing}-reference", args.destination / f"{drawing}-reference-calcul")
        report["references"][drawing] = {
            "fleche_mm": reference["fleche_mm"],
            "fleche_campagne_mm": campaign["chatgpt_briefs"][drawing]["fleche_mm"],
        }
        report["reprises"][drawing] = {}
        for engine in ENGINES:
            result = replay(drawing, engine, campaign, spec, settings, args.destination)
            result["pixel_campagne"] = campaign["reprises_appariees"][drawing][engine]
            report["reprises"][drawing][engine] = result
            print(drawing, engine, [(r["tour"], r["admis"], r.get("hors_masque_pct"), r.get("fleche_mm"), r["motif_refus"])
                                    for r in result["tours"]], flush=True)
        write_json(args.destination / "rapport.json", report)
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(args.destination / "rapport.json", report)


if __name__ == "__main__":
    main()
