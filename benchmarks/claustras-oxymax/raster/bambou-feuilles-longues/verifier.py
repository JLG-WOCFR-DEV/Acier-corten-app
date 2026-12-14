"""Banc du bambou. Compare les SVG écrits au PNG natif et rejoue le contrôle de découpe."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator
import shapely
from shapely.geometry import LineString, Point

from oxypanel.conformance import default_spec
from oxypanel.cutting_workflow import check_svg
from oxypanel.svg import read_svg

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
IMAGE = ROOT / "chatgpt-2026-11-25" / "bambou.png"
PREVIOUS = ROOT / "bambou-attaches-locales" / "raccord-renforce" / "correction-alertes" / "bambou.svg"
SPEC = dict(default_spec(), bridge_mm=3.0)


def leaf_measurements(mask, original, axis, interior, references):
    measurements = []
    for group, leaves in references.items():
        for index, leaf in enumerate(leaves):
            points = np.array(leaf, dtype=float).reshape(3, 2)
            curve = PchipInterpolator([0, .5, 1], points, axis=0)(np.linspace(0, 1, 80))
            length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))]
            blade = curve[length > min(12.5, .24 * length[-1])]
            region = LineString(blade).buffer(6.3, cap_style="flat").union(Point(curve[-1]).buffer(6.3))
            xmin, ymin, xmax, ymax = region.bounds
            ix = (axis >= xmin) & (axis <= xmax)
            iy = (axis >= ymin) & (axis <= ymax)
            crop = np.ix_(iy, ix)
            x, y = axis[ix][None, :], axis[iy][:, None]
            valid = shapely.contains_xy(region, x, y) & interior[crop]
            ref, actual = original[crop] & valid, mask[crop] & valid
            tail = LineString(curve[length > .67 * length[-1]]).buffer(5.5)
            at_tip = shapely.contains_xy(tail, x, y)
            direction = points[-1] - points[0]
            direction /= np.linalg.norm(direction)
            along = (x - points[0, 0])*direction[0] + (y - points[0, 1])*direction[1]
            def reach(metal):
                sample = along[metal & at_tip]
                return float(sample.max()) if sample.size else None
            measurements.append({
                "id": f"{group}-{index}", "pixels_metal_source": int(ref.sum()),
                "pixels_source_retrouves_pct": 100 * np.count_nonzero(ref & actual) / ref.sum(),
                "recouvrement_intersection_union_pct": 100 * np.count_nonzero(ref & actual) / np.count_nonzero(ref | actual),
                "portee_proj_source_mm": reach(ref), "portee_proj_variante_mm": reach(actual),
            })
    return measurements


def measure(path, original, axis, interior, references):
    text = path.read_bytes()
    checked = check_svg(text.decode("utf-8"), SPEC)
    geometry = read_svg(path, 400, 400, SPEC["tolerance_mm"])
    pixels = shapely.contains_xy(geometry, axis[None, :], axis[:, None])
    fat = checked["metrics"]["flatness"]
    return {
        "svg_sha256": sha256(text).hexdigest(),
        "ecart_pixels_interieur_pct": 100 * np.count_nonzero((pixels != original) & interior) / interior.sum(),
        "ecart_pixels_panneau_entier_pct": 100 * np.mean(pixels != original),
        "feuilles": leaf_measurements(pixels, original, axis, interior, references),
        "composantes_metal": checked["metrics"]["metal_components"],
        "verdict": checked["verdict"]["label"],
        "alertes": dict(Counter(f["code"] for f in checked["findings"])),
        "nombre_alertes": len(checked["findings"]),
        "densite_locale_max_m_par_m2": fat["max_local_cut_density_m_per_m2"],
        "ajour_pct": fat["open_percent"], "masse_kg": fat["mass_kg"],
        "positions_et_mesures": checked["findings"],
    }


def main():
    original = np.asarray(Image.open(IMAGE).convert("L")) <= 128
    height, width = original.shape
    assert width == height
    axis = (np.arange(width) + .5) * 400 / width
    inside = (axis > SPEC["border_mm"]) & (axis < 400 - SPEC["border_mm"])
    interior = inside[:, None] & inside[None, :]
    references = json.loads((HERE / "reperes.json").read_text())
    results = {k: measure(p, original, axis, interior, references)
               for k, p in (("precedente", PREVIOUS), ("feuilles_longues", HERE / "bambou.svg"))}
    current = results["feuilles_longues"]
    assert current["composantes_metal"] == 1 and len(current["feuilles"]) == 60
    assert all(leaf["recouvrement_intersection_union_pct"] >= 98 and
               abs(leaf["portee_proj_source_mm"] - leaf["portee_proj_variante_mm"]) < .5
               for leaf in current["feuilles"])
    results.update(brief=SPEC, fichier_png=IMAGE.name, png_sha256=sha256(IMAGE.read_bytes()).hexdigest(),
                   seuil_png=128, resolution_png_px=[width, height])
    (HERE / "rapport.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(current['feuilles'])} zones de feuilles vérifiées, {current['nombre_alertes']} alertes.")


if __name__ == "__main__":
    main()
