"""Banc d'essai de la mise en conformité laser des PNG (voir oxypanel.conformance).

Entrées : les PNG d'un dossier (par exemple ceux produits à la main dans ChatGPT), ou
`--synthetic` pour des images de contrainte fabriquées ici, qui imitent des défauts typiques
d'images générées (dégradés, traits fins, feuilles flottantes) sans prétendre les représenter.
Pour chaque image : constats du contrôle de découpe avant et après, écart au dessin d'origine,
temps. Rien n'est écrit hors du dossier de sortie demandé, qui ne doit pas exister.
"""

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from oxypanel.conformance import GEOMETRY_CODES, conform_png, default_spec
from oxypanel.model import InputError
from oxypanel.cutting_workflow import check_svg

SIZE = 1024
SCALE = 4  # dessin sur-échantillonné puis réduit : bords anticrénelés comme ceux d'un générateur d'images


def _canvas():
    image = Image.new("L", (SIZE * SCALE, SIZE * SCALE), 255)
    return image, ImageDraw.Draw(image)


def _finish(image, seed, shading=True):
    image = image.resize((SIZE, SIZE), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
    pixels = np.asarray(image).astype(float)
    rng = np.random.default_rng(seed)
    pixels = np.where(pixels < 160, pixels * 0.35 + (rng.normal(0, 6, pixels.shape) if shading else 0), pixels)
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))


def _p(*points):
    return [(x * SCALE, y * SCALE) for x, y in points]


def _curve(draw, points, width):
    draw.line(_p(*points), fill=0, width=int(width * SCALE), joint="curve")


def feuillage():
    image, draw = _canvas()
    draw.rectangle([0, 0, SIZE * SCALE - 1, SIZE * SCALE - 1], outline=0, width=14 * SCALE)  # cadre trop fin
    leaf = [
        (512 + 230 * math.sin(t), 480 - 330 * math.cos(t) * (0.55 + 0.45 * math.cos(t) ** 2))
        for t in np.linspace(0, 2 * math.pi, 120)
    ]
    draw.polygon(_p(*leaf), fill=0)
    for k in range(-4, 5):  # nervures blanches très fines
        draw.line(_p((512, 700), (512 + 30 * k, 240 + abs(k) * 25)), fill=255, width=2 * SCALE)
    draw.line(_p((512, 700), (512, 960)), fill=0, width=5 * SCALE)  # tige fine qui n'atteint pas le cadre
    return _finish(image, 1)


def bambou():
    image, draw = _canvas()
    draw.rectangle([0, 0, SIZE * SCALE - 1, SIZE * SCALE - 1], outline=0, width=22 * SCALE)
    for x, top in ((270, 140), (512, 60), (750, 220)):
        draw.rectangle([x * SCALE - 22 * SCALE, top * SCALE, x * SCALE + 22 * SCALE, (SIZE - 1) * SCALE], fill=0)
        for y in range(top + 120, SIZE - 60, 170):  # nœuds clairs étroits
            draw.rectangle([(x - 22) * SCALE, y * SCALE, (x + 22) * SCALE, (y + 4) * SCALE], fill=255)
        draw.line(_p((x + 22, top + 200), (x + 120, top + 120)), fill=0, width=4 * SCALE)  # feuille filiforme
    return _finish(image, 2)


def vagues():
    image, draw = _canvas()
    draw.rectangle([0, 0, SIZE * SCALE - 1, SIZE * SCALE - 1], outline=0, width=30 * SCALE)
    for row, y0 in enumerate((300, 512, 724)):
        pts = [(x, y0 + 60 * math.sin(x / 90 + row)) for x in range(40, SIZE - 40, 8)]
        _curve(draw, pts, 70)
        pts2 = [(x, y0 + 80 + 60 * math.sin(x / 90 + row)) for x in range(40, SIZE - 40, 8)]
        _curve(draw, pts2, 24)  # bande étroite à 2 mm de la voisine
    return _finish(image, 3)


def treillis():
    image, draw = _canvas()
    draw.rectangle([0, 0, SIZE * SCALE - 1, SIZE * SCALE - 1], outline=0, width=40 * SCALE)
    step = 130
    for k in range(-SIZE, 2 * SIZE, step):
        draw.line(_p((k, 0), (k + SIZE, SIZE)), fill=0, width=9 * SCALE)  # barres de 3,5 mm
        draw.line(_p((k, SIZE), (k + SIZE, 0)), fill=0, width=9 * SCALE)
    return _finish(image, 4)


def ramures():
    image, draw = _canvas()
    draw.rectangle([0, 0, SIZE * SCALE - 1, SIZE * SCALE - 1], outline=0, width=26 * SCALE)

    def branch(x, y, angle, length, width, depth):
        if depth == 0 or width < 1.5:
            return
        x2, y2 = x + length * math.sin(angle), y - length * math.cos(angle)
        draw.line(_p((x, y), (x2, y2)), fill=0, width=max(1, int(width * SCALE)))
        for turn in (-0.45, 0.35):
            branch(x2, y2, angle + turn, length * 0.72, width * 0.66, depth - 1)
        if depth == 1:  # petite feuille détachée au bout
            draw.ellipse(_p((x2 - 12, y2 - 12), (x2 + 12, y2 + 12)), fill=0)

    branch(512, 990, 0.0, 230, 34, 6)
    return _finish(image, 5)


MOTIFS = {"feuillage": feuillage, "bambou": bambou, "vagues": vagues, "treillis": treillis, "ramures": ramures}


def write_synthetic(destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name, draw in MOTIFS.items():
        draw().save(destination / f"{name}.png")
    return sorted(destination.glob("*.png"))


def _draw_polygons(draw, geometry, scale, fill):
    from oxypanel.geometry import polygons

    for polygon in polygons(geometry):
        draw.polygon([(x * scale, y * scale) for x, y in polygon.exterior.coords], fill=fill)
        for ring in polygon.interiors:
            draw.polygon([(x * scale, y * scale) for x, y in ring.coords], fill=(255, 255, 255))


def contact_sheet(entries, spec, path):
    """Une ligne par image : dessin d'origine (gris), version conforme (noir, d'origine en rouge là où
    le métal a été ajouté), puis la version conforme seule avec les constats restants cerclés."""
    from shapely.geometry import box

    tile = 360
    scale = tile / max(spec["width_mm"], spec["height_mm"])
    sheet = Image.new("RGB", (3 * tile + 40, len(entries) * (tile + 10) + 10), (235, 235, 235))
    for row, (raw, result) in enumerate(entries):
        top = 10 + row * (tile + 10)
        panel = box(0, 0, spec["width_mm"], spec["height_mm"])
        shape = result["geometry"]
        views = []
        for mode in range(3):
            image = Image.new("RGB", (tile, tile), (255, 255, 255))
            draw = ImageDraw.Draw(image)
            if mode == 0:
                _draw_polygons(draw, raw.intersection(panel), scale, (60, 60, 60))
            elif mode == 1:
                _draw_polygons(draw, shape, scale, (200, 40, 40))
                _draw_polygons(draw, shape.intersection(raw), scale, (0, 0, 0))
            else:
                _draw_polygons(draw, shape, scale, (0, 0, 0))
                for f in result["check"]["findings"]:
                    if f["code"] in GEOMETRY_CODES and f.get("position_mm"):
                        x, y = f["position_mm"]
                        draw.ellipse(
                            [x * scale - 9, y * scale - 9, x * scale + 9, y * scale + 9], outline=(255, 0, 0), width=3
                        )
            views.append(image)
        for column, image in enumerate(views):
            sheet.paste(image, (10 + column * (tile + 10), top))
    sheet.save(path)


def run(images, spec, destination, reference=None, *, preserve_details=False):
    rows = []
    entries = []
    for path in images:
        start = monotonic()
        row = {"image": path.name}
        try:
            result = conform_png(path, spec, preserve_details=preserve_details)
        except InputError as error:
            rows.append({**row, "error": str(error)})
            continue
        report = result["report"]
        raw = result["raw"]
        corrected = result["geometry"]
        panel_area = spec["width_mm"] * spec["height_mm"]
        entries.append((result["raw"], result))
        output = destination / (path.stem + ".svg")
        output.write_text(result["svg"], encoding="utf-8")
        written = output.read_bytes()
        verified = check_svg(written.decode("utf-8"), spec)
        row["svg_sha256"] = hashlib.sha256(written).hexdigest()
        row["local_density_m_per_m2"] = verified["metrics"]["flatness"]["max_local_cut_density_m_per_m2"]
        if reference is not None:
            previous = reference / output.name
            row["previous_svg_sha256"] = hashlib.sha256(previous.read_bytes()).hexdigest() if previous.is_file() else None
        rows.append(
            {
                **row,
                "seconds": round(monotonic() - start, 2),
                "changed_area_percent_of_panel": round(100 * corrected.symmetric_difference(raw).area / panel_area, 2),
                "final_metal_percent": round(100 * corrected.area / panel_area, 2),
                "targeted_repair_percent_of_panel": report.get("targeted_repair_percent_of_panel", 0),
                "all_remaining_codes": sorted({finding["code"] for finding in verified["findings"]}),
                **{
                    k: report[k]
                    for k in (
                        "before_codes",
                        "accepted",
                        "remaining_codes",
                        "rounds",
                        "changed_area_percent",
                        "max_deviation_mm",
                        "stems_widened",
                        "islands_removed",
                        "bridges_added",
                        "metal_share",
                        "placement",
                        "vectorization",
                    )
                },
            }
        )
    if entries:
        contact_sheet(entries, spec, destination / "comparaison.png")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--images", type=Path, help="dossier de PNG ; sinon --synthetic")
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--reference", type=Path, help="passage précédent pour comparer les empreintes des SVG")
    parser.add_argument("--preserve-details", action="store_true", help="Cadre et raccords locaux uniquement")
    parser.add_argument("--bridge-mm", type=float, help="Seuil de pont du brief (mm)")
    args = parser.parse_args()
    if args.reference and not args.reference.is_dir():
        parser.error("Dossier de référence introuvable.")
    started = datetime.now(timezone.utc).isoformat()
    args.destination.mkdir(exist_ok=False)
    spec = default_spec()
    if args.bridge_mm is not None:
        spec["bridge_mm"] = args.bridge_mm
    if args.synthetic:
        images = write_synthetic(args.destination / "entrees-synthetiques")
    elif args.images:
        images = [args.images] if args.images.is_file() else sorted(args.images.glob("*.png"))
    else:
        parser.error("Indiquez --images DOSSIER ou --synthetic.")
    if not images:
        raise SystemExit("Aucun PNG à traiter.")
    rows = run(images, spec, args.destination, args.reference, preserve_details=args.preserve_details)
    done = [r for r in rows if "error" not in r]
    summary = {
        "started_utc": started,
        "local_attachments": args.preserve_details,
        "reference": str(args.reference) if args.reference else None,
        "no_findings_after": sum(not r["all_remaining_codes"] for r in done),
        "inputs": "synthétiques (images de contrainte)" if args.synthetic else str(args.images),
        "spec": spec,
        "images": len(rows),
        "refused": len(rows) - len(done),
        "conform_before": sum(not r["before_codes"] for r in done),
        "conform_after": sum(r["accepted"] for r in done),
        "median_changed_area_percent": float(np.median([r["changed_area_percent"] for r in done])) if done else None,
        "rows": rows,
    }
    (args.destination / "rapport.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    for r in rows:
        print(
            r["image"],
            "REFUSÉE : " + r["error"]
            if "error" in r
            else f"avant {len(r['before_codes'])} constats → après {len(r['remaining_codes'])} "
            f"| changé {r['changed_area_percent']} % | écart max {r['max_deviation_mm']} mm | {r['seconds']} s",
        )
    print(f"Conformes avant : {summary['conform_before']}/{len(rows)} ; après : {summary['conform_after']}/{len(rows)}")


if __name__ == "__main__":
    main()
