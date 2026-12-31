"""Continuous local metal-width map on a regular grid (Roadmap K1).

Uses SciPy's Euclidean distance transform (local thickness via inscribed-disk cover) to colour
metal by its local width in millimetres. Regions narrower than the displayed grid step are marked
« à mesurer » rather than given a misleading number. Exact cutting findings always remain those
of the geometric analysis.
"""

import base64
import io
import math

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from shapely import wkt

from .cutting_workflow import prepare_project_analysis
from .flatness import metal_mask
from .geometry import _length, polygons
from .laser_zones import _cited
from .model import InputError

MAX_CELLS = 360_000
MIN_INTERNAL_STEP_MM = 0.25
NEAR_FACTOR = 1.5
NOTICE = (
    "Carte indicative sur grille : précision bornée par le pas affiché. "
    "Les constats exacts restent ceux de l’analyse géométrique."
)
# Distinct accessible palette (RGBA): sub-grid (« à mesurer »), below threshold, near, clear.
PALETTE = {
    "to_measure": ("#7b2cbf", (123, 44, 191, 235)),
    "below": ("#c1121f", (193, 18, 31, 225)),
    "near": ("#d97706", (217, 119, 6, 215)),
    "clear": ("#2d6a4f", (45, 106, 79, 200)),
}


def _fr(value, digits=1):
    return f"{value:.{digits}f}".replace(".", ",")


def _grid_dims(width_mm, height_mm):
    """Internal grid spacing <= displayed step / 2, keeping worst-case strip error strictly < step_mm."""
    raw = max(MIN_INTERNAL_STEP_MM, math.sqrt(width_mm * height_mm / MAX_CELLS))
    nx = max(4, math.ceil(width_mm / raw))
    ny = max(4, math.ceil(height_mm / raw))
    dx = width_mm / nx
    dy = height_mm / ny
    # Displayed step is twice the internal spacing so strip-width error stays strictly below step_mm.
    step_mm = round(2.0 * max(dx, dy), 2)
    return dx, dy, nx, ny, step_mm


def _sub_grid_regions(geometry, step_mm):
    """Exact metal regions genuinely narrower than ``step_mm``, ignoring ordinary convex corners."""
    radius = step_mm / 2.0
    core = geometry.buffer(-radius, quad_segs=8)
    opened = core.buffer(radius, quad_segs=8) if not core.is_empty else core
    residue = geometry.difference(opened) if not opened.is_empty else geometry
    min_area = (step_mm * 0.25) ** 2
    regions = []
    for piece in polygons(residue):
        if piece.area < min_area:
            continue
        # An ordinary 90° convex corner leaves a tiny triangle shorter than ~1.5 * step_mm.
        if _length(piece) < 2.0 * step_mm and not core.is_empty:
            continue
        pt = piece.representative_point()
        regions.append((piece, [round(float(pt.x), 2), round(float(pt.y), 2)]))
    return regions


def _covered_by_disk(edt, radius, sampling):
    """True at every pixel covered by at least one inscribed disk of radius >= ``radius``."""
    seeds = edt >= radius
    if not seeds.any():
        return np.zeros_like(seeds, dtype=bool)
    return distance_transform_edt(~seeds, sampling=sampling) <= radius + 1e-9


def _render_png(classes):
    """Encode class map (0=void, 1=to_measure, 2=below, 3=near, 4=clear) as a compact base64 PNG data URL."""
    ny, nx = classes.shape
    rgba = np.zeros((ny, nx, 4), dtype=np.uint8)
    for code, key in ((1, "to_measure"), (2, "below"), (3, "near"), (4, "clear")):
        rgba[classes == code] = PALETTE[key][1]
    buf = io.BytesIO()
    Image.fromarray(rgba, mode="RGBA").save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def compute(geometry, width_mm, height_mm, threshold_mm, *, rule_origin=None):
    """Compute the continuous metal-width map, summary bands and PNG overlay for one panel geometry."""
    dx, dy, nx, ny, step_mm = _grid_dims(width_mm, height_mm)
    sampling = (dy, dx)
    mask = metal_mask(geometry, dx, dy, nx, ny)
    # Pad with 1 cell of void so outer panel cut borders also count as cut edges.
    padded = np.pad(mask, 1, constant_values=False)
    edt = distance_transform_edt(padded, sampling=sampling)[1:-1, 1:-1]
    h_int = max(dx, dy)

    # Local-thickness classification via inscribed-disk covers (prevents false red borders on wide bars).
    clear_r = (NEAR_FACTOR * threshold_mm + 0.5 * h_int) / 2.0
    near_r = (threshold_mm + 0.5 * h_int) / 2.0
    min_r = (step_mm + 0.5 * h_int) / 2.0

    classes = np.zeros((ny, nx), dtype=np.uint8)
    if mask.any():
        classes[mask] = 2  # default: below threshold
        near_cover = _covered_by_disk(edt, near_r, sampling) & mask
        clear_cover = _covered_by_disk(edt, clear_r, sampling) & mask
        classes[near_cover] = 3
        classes[clear_cover] = 4
        # Pixels inside metal not covered by a disk of diameter step_mm are narrower than grid resolution.
        resolved = _covered_by_disk(edt, min_r, sampling) & mask
        unresolved_mask = mask & ~resolved
    else:
        unresolved_mask = np.zeros((ny, nx), dtype=bool)

    sub_regions = _sub_grid_regions(geometry, step_mm)
    if sub_regions:
        from shapely.ops import unary_union

        sub_mask = metal_mask(unary_union([p for p, _ in sub_regions]), dx, dy, nx, ny)
        classes[sub_mask] = 1
    elif unresolved_mask.any():
        # Sub-grid tips/slivers still mark as below threshold unless exact geometry confirmed < step_mm.
        pass

    metal_cells = int(np.count_nonzero(classes > 0))
    has_sub_grid = bool(sub_regions)

    # Ridge width estimates (2 * edt - 0.5 * h_int) on resolved metal for quantitative summary.
    # For a known strip of width W >= step_mm, max local ridge width satisfies |est - W| < step_mm.
    max_width_mm = round(max(0.0, float(2.0 * edt.max() - 0.5 * h_int)), 2) if mask.any() else 0.0

    # Locate narrowest region: exact sub-grid first, otherwise lowest local-thickness ridge pixel on resolved metal.
    min_measured_mm = None
    narrowest_position_mm = None
    if has_sub_grid:
        narrowest_position_mm = sub_regions[0][1]
    elif mask.any():
        # Local maxima of edt (medial ridge) on resolved metal ignore 1-pixel staircase corners of tilted edges.
        from scipy.ndimage import maximum_filter

        ridge = resolved & (edt >= min_r) & (edt >= maximum_filter(edt, size=3) - 1e-9)
        if ridge.any():
            ridge_widths = np.maximum(step_mm, 2.0 * edt[ridge] - 0.5 * h_int)
            idx = int(np.argmin(ridge_widths))
            ys, xs = np.nonzero(ridge)
            narrowest_position_mm = [round((float(xs[idx]) + 0.5) * dx, 2), round((float(ys[idx]) + 0.5) * dy, 2)]
            min_measured_mm = round(float(ridge_widths[idx]), 2)

    bands = []
    specs = [
        ("to_measure", f"Plus fin que {_fr(step_mm)} mm · à mesurer", 1),
        ("below", f"Sous le repère (< {_fr(threshold_mm)} mm)", 2),
        ("near", f"Entre {_fr(threshold_mm)} et {_fr(NEAR_FACTOR * threshold_mm)} mm", 3),
        ("clear", f"Confortable (≥ {_fr(NEAR_FACTOR * threshold_mm)} mm)", 4),
    ]
    for key, label, code in specs:
        count = int(np.count_nonzero(classes == code))
        bands.append(
            {
                "key": key,
                "label": label,
                "color": PALETTE[key][0],
                "area_percent": round(100.0 * count / metal_cells, 1) if metal_cells else 0.0,
            }
        )

    return {
        "width_mm": float(width_mm),
        "height_mm": float(height_mm),
        "step_mm": step_mm,
        "grid_size": [nx, ny],
        "threshold_mm": float(threshold_mm),
        "rule": rule_origin,
        "min_measured_mm": min_measured_mm,
        "min_label": "à mesurer" if has_sub_grid or min_measured_mm is None else f"{_fr(min_measured_mm)} mm",
        "max_measured_mm": max_width_mm,
        "has_sub_grid_metal": has_sub_grid,
        "sub_grid_count": len(sub_regions),
        "narrowest_position_mm": narrowest_position_mm,
        "bands": bands,
        "image_png": _render_png(classes),
        "notice": NOTICE,
    }


def inspect_project(root, panel, expected_revision=None):
    """Read-only continuous metal-width map for one analysed panel."""
    prepared = prepare_project_analysis(root)
    project = prepared.project
    if project["dirty"] or not project["active_revision"]:
        raise InputError("Analysez le panneau avant d’afficher la carte des largeurs : ses réglages ont changé.")
    if expected_revision is not None and expected_revision != project["active_revision"]:
        raise InputError("La révision a changé : relancez la carte des largeurs.", code="review_context_conflict")
    if type(panel) is not int or not 1 <= panel <= prepared.settings.panels:
        raise InputError("Panneau inconnu.")
    revision = next(r for r in project["revisions"] if r["id"] == project["active_revision"])
    geometry = wkt.loads((prepared.root / revision["directory"] / f"panel-{panel:02d}.wkt").read_text())
    bridge_rule = prepared.rules["bridges"]
    result = compute(
        geometry,
        prepared.settings.panel_width_mm,
        prepared.settings.panel_height_mm,
        float(bridge_rule["threshold_mm"]),
        rule_origin=_cited(bridge_rule),
    )
    return {
        "schema_version": 1,
        "kind": "MetalWidthMap",
        "revision": project["active_revision"],
        "panel": panel,
        **result,
    }
