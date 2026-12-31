"""Part of the view a panel stops, seen square on and from the side.

A sight line crossing the panel at horizontal angle θ from its normal passes only
if it stays in a cut-out through the whole thickness t: entering at x, it leaves
at x + t·tan θ. Each run of metal along a horizontal line therefore also stops the
lines entering up to t·tan θ before it. Runs are exact along each line (the
contours' own crossings), the lines are spaced `step_mm` apart up the panel.
Pure geometry: no light, no viewer distance, no frame or posts.
"""

import math

import numpy as np
import shapely

from .flatness import _crossings, _edges
from .mechanical_case import number
from .model import InputError

ANGLES_DEG = (0, 30, 45, 60)
HEIGHT_BANDS = 4


def occlusion(geometry, width_mm, height_mm, thickness_mm, angles_deg=ANGLES_DEG, step_mm=0.5, bands=HEIGHT_BANDS):
    """{"angles_deg", "occluded", "thickness_mm", "step_mm", "height_bands"}: share of sight lines stopped.

    `geometry` is one panel in its own frame, x in [0, width_mm], y in [0, height_mm] (y down from top edge).
    `height_bands` splits the panel from bottom (0 mm) to top (`height_mm`) so an eye-level opening
    stands out separately from the overall metal share."""
    lines = max(1, math.ceil(height_mm / step_mm))
    dy = height_mm / lines
    edges = _edges(geometry)
    if len(edges):
        # Lines along x: the crossings take (u, v) = (y, x).
        row, start, end = _crossings(edges[:, [1, 0, 3, 2]], dy, lines)
    else:
        row = np.empty(0, dtype=int)
        start = end = np.empty(0, dtype=float)
    start, end = np.clip(start, 0, width_mm), np.clip(end, 0, width_mm)
    first = np.r_[True, row[1:] != row[:-1]] if len(row) else np.empty(0, bool)
    gap = np.where(first, start, start - np.r_[0.0, end[:-1]])
    runs = end - start
    occluded = []
    line_stopped = {}
    for angle in angles_deg:
        shade = thickness_mm * math.tan(math.radians(angle))
        # Runs are sorted along each line and their ends increase: a run's shadow, `shade` wide,
        # reaches at most back to the run just before it, or to the panel's left edge for the first one.
        seg = runs + np.minimum(gap, shade)
        stopped = seg.sum()
        occluded.append(float(min(1.0, stopped / (lines * width_mm))))
        if angle in (0, 45):
            per_row = np.bincount(row, weights=seg, minlength=lines) if len(row) else np.zeros(lines)
            line_stopped[angle] = np.minimum(per_row, width_mm)
    if 0 not in line_stopped:
        per_row = np.bincount(row, weights=runs, minlength=lines) if len(row) else np.zeros(lines)
        line_stopped[0] = np.minimum(per_row, width_mm)
    if 45 not in line_stopped:
        shade45 = thickness_mm * math.tan(math.radians(45))
        seg45 = runs + np.minimum(gap, shade45)
        per_row45 = np.bincount(row, weights=seg45, minlength=lines) if len(row) else np.zeros(lines)
        line_stopped[45] = np.minimum(per_row45, width_mm)

    band_count = max(1, int(bands))
    # Row i sits at y = (i + 0.5) * dy from top, i.e. height from bottom = height_mm - y.
    row_z = height_mm - (np.arange(lines) + 0.5) * dy
    band_height = height_mm / band_count
    height_bands = []
    for idx in range(band_count):
        low = idx * band_height
        high = (idx + 1) * band_height
        mask = (row_z >= low) & (row_z <= high if idx == band_count - 1 else row_z < high)
        count = int(mask.sum())
        if count:
            occ0 = float(min(1.0, line_stopped[0][mask].sum() / (count * width_mm)))
            occ45 = float(min(1.0, line_stopped[45][mask].sum() / (count * width_mm)))
        else:
            occ0 = occ45 = 0.0
        height_bands.append(
            {
                "bottom_mm": round(low, 2),
                "top_mm": round(high, 2),
                "occluded_0_deg": occ0,
                "occluded_45_deg": occ45,
            }
        )

    return {
        "angles_deg": list(angles_deg),
        "occluded": occluded,
        "thickness_mm": thickness_mm,
        "step_mm": dy,
        "height_bands": height_bands,
    }


# Metal the workshop cuts is at least this wide: planes across the thickness never lie further apart, sideways.
SMALLEST_BAR_MM = 3.0
MAX_PLANES = 9


def _scaled(geometry, factor, shift_x, shift_y, flip=1.0):
    return shapely.transform(geometry, lambda c: c * (factor, factor * flip) + (shift_x, shift_y))


def privacy_sightlines(
    geometries,
    panel_width_mm,
    panel_height_mm,
    thickness_mm,
    *,
    gap_mm=0.0,
    post_width_mm=0.0,
    ground_clearance_mm=0.0,
    observer_distance_mm=3000.0,
    observer_eye_mm=1650.0,
    observer_x_mm=None,
    target_distance_mm=2000.0,
    target_width_mm=None,
    target_bottom_mm=800.0,
    target_top_mm=1700.0,
    target_x_mm=None,
):
    """Share of an upright rectangular target an eye sees across one to several panels, as exact areas.

    Seen from the eye, the drawing cast on the target is the drawing scaled: what stays visible is the target
    minus that shadow, polygon against polygon, with no sampling grid. The plate's thickness is followed on
    planes from its front face to its back, close enough for no bar of `SMALLEST_BAR_MM` to slip between two.
    A joint is open except behind its post, centred and at most as wide as the joint. The visible part is
    split between cut-outs, joints and what passes around the assembly.
    """
    if not geometries:
        raise InputError("Au moins un panneau est requis pour la mesure d’intimité.")
    n_panels = len(geometries)
    gap = number(gap_mm, "intervalle entre panneaux", 0.0, 500.0)
    post = number(post_width_mm, "largeur de poteau", 0.0, 500.0)
    clearance = number(ground_clearance_mm, "garde au sol", 0.0, 3000.0)
    obs_dist = number(observer_distance_mm, "distance observateur", 100.0, 50000.0)
    obs_eye = number(observer_eye_mm, "hauteur des yeux observateur", 100.0, 15000.0)
    tgt_dist = number(target_distance_mm, "distance cible", 100.0, 50000.0)
    tgt_bottom = number(target_bottom_mm, "bas de la cible", 0.0, 10000.0)
    tgt_top = number(target_top_mm, "haut de la cible", 10.0, 15000.0)
    if tgt_top <= tgt_bottom:
        raise InputError("Le haut de la cible doit être supérieur à son bas.")

    pitch = panel_width_mm + gap
    assembly_width = n_panels * panel_width_mm + (n_panels - 1) * gap
    obs_x = assembly_width / 2.0 if observer_x_mm is None else number(observer_x_mm, "position latérale observateur", -20000.0, 20000.0 + assembly_width)
    tgt_w = assembly_width if target_width_mm is None else number(target_width_mm, "largeur de la cible", 50.0, 20000.0)
    tgt_x = assembly_width / 2.0 if target_x_mm is None else number(target_x_mm, "position latérale cible", -20000.0, 20000.0 + assembly_width)
    target = shapely.box(tgt_x - tgt_w / 2.0, tgt_bottom, tgt_x + tgt_w / 2.0, tgt_top)

    # The assembly in the plane of the plates: x along it, z up from the ground.
    low, high = clearance, clearance + panel_height_mm
    metal = [_scaled(shape, 1.0, i * pitch, high, flip=-1.0) for i, shape in enumerate(geometries)]
    plates = [shapely.box(i * pitch, low, i * pitch + panel_width_mm, high) for i in range(n_panels)]
    joints = [shapely.box(i * pitch + panel_width_mm, low, (i + 1) * pitch, high) for i in range(n_panels - 1)] if gap else []
    half_post = min(gap, post) / 2.0
    if half_post:
        centres = [i * pitch + panel_width_mm + gap / 2.0 for i in range(n_panels - 1)]
        metal += [shapely.box(x - half_post, low, x + half_post, high) for x in centres]

    span = obs_dist + tgt_dist
    # Furthest a sight line to the target moves along the plate, per millimetre of depth.
    slope = math.hypot(
        abs(tgt_x - obs_x) + tgt_w / 2.0, max(abs(tgt_top - obs_eye), abs(tgt_bottom - obs_eye))
    ) / span
    planes = min(MAX_PLANES, max(2, math.ceil(thickness_mm * slope / SMALLEST_BAR_MM) + 1))

    def cast(shapes, depth):
        factor = span / (obs_dist + depth)
        return _scaled(np.asarray(shapes, dtype=object), factor, obs_x * (1.0 - factor), obs_eye * (1.0 - factor))

    visible = target
    for depth in np.linspace(-thickness_mm / 2.0, thickness_mm / 2.0, planes):
        for shadow in cast(metal, depth):
            visible = visible.difference(shadow)
    faces = (-thickness_mm / 2.0, thickness_mm / 2.0)
    seen_plates = [shapely.union_all([cast([plate], depth)[0] for depth in faces]) for plate in plates]
    area = target.area
    left = visible.difference(shapely.union_all(seen_plates))
    through_gap = sum(
        left.intersection(shapely.union_all([cast([joint], depth)[0] for depth in faces])).area for joint in joints
    )
    visible_share = min(1.0, visible.area / area)
    gap_share = min(1.0, through_gap / area)
    around_share = min(1.0, max(0.0, (left.area - through_gap) / area))
    by_panel = []
    for index, (shape, seen) in enumerate(zip(geometries, seen_plates), 1):
        behind = target.intersection(seen).area
        by_panel.append(
            {
                "panel": index,
                "metal_ratio": float(min(1.0, max(0.0, shape.area / (panel_width_mm * panel_height_mm)))),
                "target_share": float(min(1.0, behind / area)),
                "visible_fraction": float(min(1.0, visible.intersection(seen).area / behind)) if behind else None,
            }
        )
    return {
        "metal_ratio": float(sum(row["metal_ratio"] for row in by_panel) / n_panels),
        "visible_fraction": float(visible_share),
        "occluded_fraction": float(1.0 - visible_share),
        "breakdown": {
            "blocked_by_metal": float(1.0 - visible_share),
            "through_cutout": float(max(0.0, visible_share - gap_share - around_share)),
            "through_gap": float(gap_share),
            "around_frame": float(around_share),
        },
        "by_panel": by_panel,
        "scene": {
            "panels": n_panels,
            "panel_width_mm": float(panel_width_mm),
            "panel_height_mm": float(panel_height_mm),
            "thickness_mm": float(thickness_mm),
            "gap_mm": gap,
            "post_width_mm": post,
            "ground_clearance_mm": clearance,
            "assembly_width_mm": float(assembly_width),
            "observer_distance_mm": obs_dist,
            "observer_eye_mm": obs_eye,
            "observer_x_mm": obs_x,
            "target_distance_mm": tgt_dist,
            "target_width_mm": tgt_w,
            "target_bottom_mm": tgt_bottom,
            "target_top_mm": tgt_top,
            "target_x_mm": tgt_x,
        },
    }
