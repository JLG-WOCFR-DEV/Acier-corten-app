"""Banc sur packshots. Argument : répertoire de photos (téléchargées si absentes)."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import numpy as np
from PIL import Image
from oxypanel.conformance import conform_trace, fit, vectorize_mask
from oxypanel.cutting_workflow import check_svg
from oxypanel.svg import write_svg

OUT = Path(__file__).resolve().parent
CACHE = Path(sys.argv[1])
CACHE.mkdir(exist_ok=True, parents=True)
BASE = "https://fr.jardins-animes.com/images/"
SPEC = dict(width_mm=800, height_mm=1800, thickness_mm=1, process="laser",
            bridge_mm=3, hole_mm=3, border_mm=3, tolerance_mm=0.5,
            supplier="Atelier non renseigné", material="Acier")
# Rectangles de face mesurés sur les packshots de 1200 px. Bords droits exclus.
VIEWS = [
    ("3715", "grand-panneau-deco-laser-1.jpg", [(345,29,855,1175)]),
    ("5214", "panneau-deco-corten-fleurs-1.jpg", [(354,44,846,1154)]),
    ("3718", "panneau-deco-laser-fleurs.jpg", [(x,275,x+388,1149) for x in (17,407,797)]),
    ("5213", "panneau-decoratif-metal-corten-fleurs.jpg", [(x,274,x+388,1150) for x in (15,406,799)]),
]

def measure(source, crop, key, work):
    gray = np.array(Image.open(source).convert("L").crop(crop))
    sensitivities = {str(t): round(100 * float((gray > t).mean()), 2) for t in (145,170,195)}
    mask = work / "mask.png"
    Image.fromarray(np.uint8(gray > 170) * 255).save(mask)
    shape, w, h, method = vectorize_mask(mask, work)
    shape, scale = fit(shape, w, h, SPEC)
    shape = shape.simplify(0.65)
    svg = write_svg(work / "trace-mm.svg", shape, 800, 1800)
    baseline = OUT / (key + ".svg")
    if baseline.read_bytes() != svg.encode():
        raise ValueError(f"{key} : le tracé diffère du banc de référence")
    _, checked_svg, result, repair = conform_trace(shape, SPEC, max(scale["scale_mm_per_px"]))
    if checked_svg != svg or not repair.get("photo_review_required"):
        raise ValueError(f"{key} : la mise en conformité doit conserver le tracé photo")

    m = result["metrics"]
    return dict(svg_sha256=result["source_sha256"], matches_baseline=True,
                raster_review=[{"code": f["code"], "position_mm": f.get("position_mm"), "evidence": f["evidence"]}
                               for f in result["findings"] if "source_mm_per_pixel" in f["evidence"]],
                crop=crop, scale=scale, vectorization=method, raster_open_percent=sensitivities,
                status=result["geometry_status"], findings=dict(Counter(f["code"] for f in result["findings"])),
                open_percent=m["open_area_percent"], mass_kg=m["mass_kg"], components=m["metal_components"],
                holes=m["holes"], max_density=m["flatness"]["max_local_cut_density_m_per_m2"],
                density_limit=m["flatness"]["cut_density_limit_m_per_m2"])

def main():
    rows = {}
    for ref, name, crops in VIEWS:
        source = CACHE / name
        if not source.exists():
            with urlopen(BASE + name, timeout=30) as response:
                source.write_bytes(response.read())
        for idx, crop in enumerate(crops, 1):
            key = ref + "-" + str(idx)
            with TemporaryDirectory() as work:
                rows[key] = dict(image=BASE + name, sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                                 **measure(source, crop, key, Path(work)))
            print(key, rows[key]["status"], flush=True)
    bamboo = OUT.parent / "raster/bambou-feuilles-longues"
    spec = json.loads((bamboo / "rejeu-png.json").read_text())["spec"]
    path = bamboo / "cannes-pleines/bambou.svg"
    result = check_svg(path.read_text(), spec)
    baseline = json.loads((path.parent / "retouche.json").read_text())["apres"]
    if result["source_sha256"] != baseline:
        raise ValueError("Bambou : le SVG diffère du motif à cannes pleines")
    metrics = result["metrics"]
    bamboo_result = dict(source=str(path.relative_to(OUT.parent)), svg_sha256=result["source_sha256"],
                         status=result["geometry_status"], findings=dict(Counter(f["code"] for f in result["findings"])),
                         mass_kg=metrics["mass_kg"], components=metrics["metal_components"],
                         max_density=metrics["flatness"]["max_local_cut_density_m_per_m2"])
    (OUT / "resultats.json").write_text(json.dumps(dict(spec=SPEC, rows=rows, bambou=bamboo_result), indent=2) + "\n")

if __name__ == "__main__":
    main()
