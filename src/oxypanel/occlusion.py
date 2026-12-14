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


def _sample_plate_hits(geometries, x_mm, y_svg_mm, panel_width_mm, panel_height_mm, gap_mm, post_width_mm):
    """Classify ray intersections on one vertical plane (entry or exit of the assembly).

    Returns integer codes per ray:
      0 = around_frame (outside assembly footprint)
      1 = blocked_by_metal (panel metal or opaque post)
      2 = through_cutout (inside a panel's bounding rectangle, not on metal)
      3 = through_gap (in an open gap between panels, outside post width)
    And panel_index (1..N for rays hitting a panel box, 0 otherwise).
    """
    n_panels = len(geometries)
    pitch = panel_width_mm + gap_mm
    assembly_width = n_panels * panel_width_mm + max(0, n_panels - 1) * gap_mm
    codes = np.zeros(len(x_mm), dtype=np.int8)
    panel_idx = np.zeros(len(x_mm), dtype=np.int16)

    in_height = (y_svg_mm >= 0.0) & (y_svg_mm <= panel_height_mm)
    in_assembly = in_height & (x_mm >= 0.0) & (x_mm <= assembly_width)
    if not np.any(in_assembly):
        return codes, panel_idx

    # Outer posts (optional, sitting flush outside the assembly edges are not assumed; posts sit in gaps).
    # First check each panel footprint [offset, offset + panel_width_mm].
    for idx, geom in enumerate(geometries):
        x0 = idx * pitch
        x1 = x0 + panel_width_mm
        hit_box = in_assembly & (x_mm >= x0) & (x_mm <= x1)
        if not np.any(hit_box):
            continue
        local_x = x_mm[hit_box] - x0
        local_y = y_svg_mm[hit_box]
        shapely.prepare(geom)
        on_metal = shapely.intersects_xy(geom, local_x, local_y)
        indices = np.flatnonzero(hit_box)
        codes[indices] = np.where(on_metal, 1, 2)
        panel_idx[indices] = idx + 1

    # Gaps between adjacent panels: center of gap may hold an opaque post of width `post_width_mm`.
    if gap_mm > 0.0 and n_panels > 1:
        half_post = min(gap_mm, max(0.0, post_width_mm)) / 2.0
        for idx in range(n_panels - 1):
            g0 = idx * pitch + panel_width_mm
            g1 = g0 + gap_mm
            in_gap = in_assembly & (x_mm > g0) & (x_mm < g1)
            if not np.any(in_gap):
                continue
            center = 0.5 * (g0 + g1)
            on_post = np.abs(x_mm[in_gap] - center) <= half_post if half_post > 0.0 else np.zeros(int(in_gap.sum()), bool)
            indices = np.flatnonzero(in_gap)
            codes[indices] = np.where(on_post, 1, 3)

    return codes, panel_idx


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
    grid_x=60,
    grid_z=40,
):
    """Project geometric sightlines from an observer to a target across a single or multi-panel screen.

    Separates pure metal share from true geometric visibility through cutouts, open panel joints,
    and lines passing around the assembly frame. Plate thickness is modeled via entry/exit plane checks.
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

    assembly_width = n_panels * panel_width_mm + max(0, n_panels - 1) * gap
    obs_x = assembly_width / 2.0 if observer_x_mm is None else number(observer_x_mm, "position latérale observateur", -20000.0, 20000.0 + assembly_width)
    tgt_w = assembly_width if target_width_mm is None else number(target_width_mm, "largeur de la cible", 50.0, 20000.0)
    tgt_x = assembly_width / 2.0 if target_x_mm is None else number(target_x_mm, "position latérale cible", -20000.0, 20000.0 + assembly_width)

    nx = int(number(grid_x, "grille horizontale", 4, 200))
    nz = int(number(grid_z, "grille verticale", 4, 200))
    xs = tgt_x - tgt_w / 2.0 + (np.arange(nx) + 0.5) * (tgt_w / nx)
    zs = tgt_bottom + (np.arange(nz) + 0.5) * ((tgt_top - tgt_bottom) / nz)
    tx, tz = np.meshgrid(xs, zs)
    tx = tx.ravel()
    tz = tz.ravel()
    total_rays = len(tx)

    # Ray from (obs_x, obs_eye, -obs_dist) to (tx, tz, +tgt_dist); plate faces at z = -t/2 and +t/2.
    span_depth = obs_dist + tgt_dist
    t_entry = (obs_dist - thickness_mm / 2.0) / span_depth
    t_exit = (obs_dist + thickness_mm / 2.0) / span_depth

    x_entry = obs_x + t_entry * (tx - obs_x)
    z_entry = obs_eye + t_entry * (tz - obs_eye)
    y_entry_svg = (clearance + panel_height_mm) - z_entry

    x_exit = obs_x + t_exit * (tx - obs_x)
    z_exit = obs_eye + t_exit * (tz - obs_eye)
    y_exit_svg = (clearance + panel_height_mm) - z_exit

    code_entry, panel_entry = _sample_plate_hits(geometries, x_entry, y_entry_svg, panel_width_mm, panel_height_mm, gap, post)
    code_exit, panel_exit = _sample_plate_hits(geometries, x_exit, y_exit_svg, panel_width_mm, panel_height_mm, gap, post)

    # A ray is blocked if EITHER entry or exit face hits metal or a post (thickness shading in 3D).
    blocked = (code_entry == 1) | (code_exit == 1)
    # Otherwise, classify where the unobstructed ray passes (prefer cutout > gap > around_frame).
    through_cutout = (~blocked) & ((code_entry == 2) | (code_exit == 2))
    through_gap = (~blocked) & (~through_cutout) & ((code_entry == 3) | (code_exit == 3))
    around_frame = (~blocked) & (~through_cutout) & (~through_gap)

    blocked_share = float(blocked.sum() / total_rays)
    cutout_share = float(through_cutout.sum() / total_rays)
    gap_share = float(through_gap.sum() / total_rays)
    around_share = float(around_frame.sum() / total_rays)
    visible_fraction = float(1.0 - blocked_share)

    panel_area = panel_width_mm * panel_height_mm
    by_panel = []
    for idx, geom in enumerate(geometries, 1):
        metal_ratio_i = float(min(1.0, max(0.0, geom.area / panel_area)))
        hit_panel = (panel_entry == idx) | (panel_exit == idx)
        n_hit = int(hit_panel.sum())
        if n_hit:
            vis_i = float(((~blocked) & hit_panel).sum() / n_hit)
        else:
            vis_i = None
        by_panel.append(
            {
                "panel": idx,
                "metal_ratio": metal_ratio_i,
                "rays_intersecting": n_hit,
                "visible_fraction": vis_i,
            }
        )

    metal_ratio = float(sum(row["metal_ratio"] for row in by_panel) / n_panels)
    return {
        "schema_version": 1,
        "purpose": "geometric_privacy_sightlines",
        "metal_ratio": metal_ratio,
        "visible_fraction": visible_fraction,
        "occluded_fraction": blocked_share,
        "breakdown": {
            "blocked_by_metal": blocked_share,
            "through_cutout": cutout_share,
            "through_gap": gap_share,
            "around_frame": around_share,
        },
        "by_panel": by_panel,
        "sample_grid": [nx, nz],
        "rays_count": total_rays,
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
