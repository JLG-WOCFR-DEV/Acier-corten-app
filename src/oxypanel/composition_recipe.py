"""Deterministic, offline-reproducible composition recipes (Roadmap B2, starting with bamboo).

Describes large-scale layout (canes), foliage clusters, deliberate openings, bindings,
generator version, seed, dimensions, locked solid zones and provenance links.
"""
from __future__ import annotations

from math import cos, pi, sin
from random import Random
import re
from shapely import normalize as normalize_geometry
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from .geometry import polygons
from .mechanical_case import digest, number
from .model import InputError

GENERATOR_ID = "oxypanel.composition.bamboo"
GENERATOR_VERSION = 1
SUPPORTED_GENERATOR_VERSIONS = (1, 2)
CLEAR_OPENING_AREA_TOLERANCE_MM2 = 1e-3

FAMILIES = ("bamboo", "branches", "foliage", "waves", "lattice")
FAMILY_LAYOUTS = {
    "bamboo": ("offcenter_grove", "vertical_curtain", "diagonal_opening"),
    "branches": ("single_trunk", "twin_trees", "continuous_canopy"),
    "foliage": ("lower_masses", "sparse_canopy", "light_clearings"),
    "waves": ("slow_swell", "dual_rhythm", "oblique_ribbons"),
    "lattice": ("regular_grid", "local_gradient", "direction_shift"),
}
LAYOUTS = FAMILY_LAYOUTS["bamboo"]
ALL_LAYOUTS = tuple(layout for items in FAMILY_LAYOUTS.values() for layout in items)
DENSE_BANDS = ("none", "bottom", "center", "top")
OPENING_MODES = ("leafless", "clear")

_ALLOWED_KEYS = frozenset(
    (
        "family",
        "generator_version",
        "seed",
        "layout",
        "cane_count",
        "cane_width_mm",
        "cluster_bias",
        "twig_width_mm",
        "leaf_length_mm",
        "leaf_width_mm",
        "node_step_mm",
        "dense_band",
        "opening_zone",
        "opening_mode",
        "border_mm",
        "binding_heights_ratio",
        "binding_width_mm",
        "locked_zones",
        "source_links",
        "combine",
    )
)
_COMBINE_KEYS = frozenset(("top", "bottom", "split_y_ratio", "seam_width_mm"))
_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
_SOURCE_LINK_KEYS = frozenset(("brief_sha256", "source_sha256", "ai_archive_sha256", "deterministic"))


def _validate_rect(rect, settings, label):
    if not isinstance(rect, (list, tuple)) or len(rect) != 4:
        raise InputError(f"{label} : rectangle [x, y, largeur, hauteur] requis.")
    x = number(rect[0], f"{label} X", 0.0, settings.panel_width_mm)
    y = number(rect[1], f"{label} Y", 0.0, settings.panel_height_mm)
    w = number(rect[2], f"{label} largeur", 1.0, settings.panel_width_mm)
    h = number(rect[3], f"{label} hauteur", 1.0, settings.panel_height_mm)
    if x + w > settings.panel_width_mm + 1e-9 or y + h > settings.panel_height_mm + 1e-9:
        raise InputError(f"{label} doit tenir dans le panneau ({settings.panel_width_mm:g} × {settings.panel_height_mm:g} mm).")
    return [float(x), float(y), float(w), float(h)]


def _validate_source_links(links):
    if links is None:
        return None
    if not isinstance(links, dict) or not set(links).issubset(_SOURCE_LINK_KEYS):
        raise InputError("Liens de source de composition inconnus.")
    clean = {}
    for key in ("brief_sha256", "source_sha256", "ai_archive_sha256"):
        if key in links and links[key] is not None:
            val = links[key]
            if not isinstance(val, str) or not _SHA256_RE.fullmatch(val):
                raise InputError(f"{key} : empreinte SHA-256 hexadécimale requise.")
            clean[key] = val
    if "deterministic" in links and links["deterministic"] is not None:
        if type(links["deterministic"]) is not bool:
            raise InputError("deterministic : booléen requis.")
        clean["deterministic"] = links["deterministic"]
    return clean or None


def validate_composition(parameters, settings, *, _allow_combine=True):
    """Fail-closed validation and normalization of a B2/B4 composition recipe step."""
    if not isinstance(parameters, dict):
        raise InputError("Paramètres de composition illisibles.")
    unknown = set(parameters) - _ALLOWED_KEYS
    if unknown:
        raise InputError(f"Paramètres de composition inconnus : {', '.join(sorted(unknown))}.")
    family = parameters.get("family", "bamboo")
    if family not in FAMILIES:
        raise InputError(f"Famille de composition non prise en charge : {family}.")
    gen_version = parameters.get("generator_version", GENERATOR_VERSION)
    if type(gen_version) is not int or gen_version not in SUPPORTED_GENERATOR_VERSIONS:
        raise InputError(f"Version du générateur de composition non prise en charge : {gen_version}.")
    seed = parameters.get("seed", 1)
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise InputError("Graine de composition : entier entre 0 et 2 147 483 647 requis.")
    default_layout = "vertical_curtain" if family == "bamboo" else FAMILY_LAYOUTS[family][0]
    layout = parameters.get("layout", default_layout)
    if layout not in FAMILY_LAYOUTS[family]:
        raise InputError(f"Mise en page de composition inconnue pour la famille {family} : {layout}.")

    width = float(settings.panel_width_mm)
    height = float(settings.panel_height_mm)
    min_dim = min(width, height)

    cane_count = parameters.get("cane_count", 4)
    if type(cane_count) is not int or not 2 <= cane_count <= 8:
        raise InputError("Nombre de cannes : entier entre 2 et 8 requis.")
    cane_width = number(parameters.get("cane_width_mm", min(34.0, width * 0.045)), "largeur de canne", 6.0, min(120.0, width / 4))
    cluster_bias = number(parameters.get("cluster_bias", 0.0), "décentrage des cannes", -1.0, 1.0)
    twig_width = number(parameters.get("twig_width_mm", min(20.0, cane_width * 0.7)), "largeur de rameau", 4.0, cane_width)
    leaf_length = number(parameters.get("leaf_length_mm", min(105.0, width * 0.14)), "longueur de feuille", 20.0, min(220.0, width * 0.45))
    leaf_width = number(parameters.get("leaf_width_mm", min(38.0, leaf_length * 0.4)), "largeur de feuille", 8.0, leaf_length * 0.8)
    node_step = number(parameters.get("node_step_mm", min(260.0, max(80.0, height / 6.5))), "pas des nœuds", 60.0, height / 2)

    dense_band = parameters.get("dense_band", "none")
    if dense_band not in DENSE_BANDS:
        raise InputError(f"Bande dense inconnue : {dense_band}.")

    opening_zone = parameters.get("opening_zone")
    if opening_zone is not None:
        opening_zone = _validate_rect(opening_zone, settings, "espace vide")
    opening_mode = parameters.get("opening_mode", "leafless")
    if opening_mode not in OPENING_MODES:
        raise InputError(f"Mode d’ouverture inconnu : {opening_mode}.")
    if opening_mode == "clear" and gen_version < 2:
        raise InputError(
            "Le mode d’ouverture « entièrement vide » (clear) exige generator_version = 2 "
            "(la v1 conserve son rejeu « sans feuilles »)."
        )

    default_border = max(float(settings.ligament_alert_mm), min(45.0, min_dim * 0.06))
    border = number(parameters.get("border_mm", default_border), "bordure", max(3.0, float(settings.ligament_alert_mm)), min_dim * 0.25)

    ratios_raw = parameters.get("binding_heights_ratio", [0.34, 0.66])
    if not isinstance(ratios_raw, list) or not 1 <= len(ratios_raw) <= 4:
        raise InputError("Hauteurs d’attaches : liste de 1 à 4 ratios dans ]0,15 ; 0,85[ requise.")
    ratios = sorted(number(r, "hauteur d’attache", 0.15, 0.85) for r in ratios_raw)
    binding_width = number(parameters.get("binding_width_mm", min(45.0, max(12.0, height * 0.028))), "largeur d’attache", 6.0, min(100.0, height * 0.12))

    locked_raw = parameters.get("locked_zones")
    locked_zones = []
    if locked_raw is not None:
        if not isinstance(locked_raw, list) or len(locked_raw) > 16:
            raise InputError("Zones verrouillées : liste d’au plus 16 rectangles requise.")
        locked_zones = [_validate_rect(rect, settings, "zone verrouillée") for rect in locked_raw]

    source_links = _validate_source_links(parameters.get("source_links"))

    combine_raw = parameters.get("combine")
    combine_clean = None
    if combine_raw is not None:
        if not _allow_combine:
            raise InputError("Combinaison imbriquée non prise en charge (profondeur maximale 1).")
        if gen_version < 2:
            raise InputError("La combinaison de deux variantes exige generator_version = 2.")
        if not isinstance(combine_raw, dict) or not set(combine_raw).issubset(_COMBINE_KEYS):
            raise InputError("Paramètres de combinaison inconnus ou illisibles.")
        if "top" not in combine_raw or "bottom" not in combine_raw:
            raise InputError("La combinaison requiert les spécifications « top » et « bottom ».")
        split_y_ratio = number(combine_raw.get("split_y_ratio", 0.5), "hauteur de raccord", 0.25, 0.75)
        default_seam_w = min(45.0, max(float(settings.ligament_alert_mm) * 1.5, height * 0.028, 12.0))
        seam_min = max(6.0, float(settings.ligament_alert_mm))
        seam_max = max(seam_min, min(100.0, height * 0.12))
        seam_width_mm = number(
            combine_raw.get("seam_width_mm", min(seam_max, max(seam_min, default_seam_w))),
            "largeur de raccord",
            seam_min,
            seam_max,
        )
        top_spec = validate_composition(combine_raw["top"], settings, _allow_combine=False)
        bottom_spec = validate_composition(combine_raw["bottom"], settings, _allow_combine=False)
        combine_clean = {
            "top": top_spec,
            "bottom": bottom_spec,
            "split_y_ratio": float(split_y_ratio),
            "seam_width_mm": float(seam_width_mm),
        }

    if opening_zone is not None and opening_mode == "clear":
        ox, oy, ow, oh = opening_zone
        obox = box(ox, oy, ox + ow, oy + oh)
        for rect in locked_zones:
            lx, ly, lw, lh = rect
            if obox.intersection(box(lx, ly, lx + lw, ly + lh)).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
                raise InputError(
                    f"Conflit entre fenêtre entièrement vide {opening_zone} et réserve pleine {rect}."
                )

    return {
        "family": family,
        "generator_version": gen_version,
        "seed": seed,
        "layout": layout,
        "cane_count": cane_count,
        "cane_width_mm": float(cane_width),
        "cluster_bias": float(cluster_bias),
        "twig_width_mm": float(twig_width),
        "leaf_length_mm": float(leaf_length),
        "leaf_width_mm": float(leaf_width),
        "node_step_mm": float(node_step),
        "dense_band": dense_band,
        **({"opening_zone": opening_zone} if opening_zone is not None else {}),
        **({"opening_mode": opening_mode} if (opening_zone is not None or opening_mode != "leafless") else {}),
        "border_mm": float(border),
        "binding_heights_ratio": [float(r) for r in ratios],
        "binding_width_mm": float(binding_width),
        **({"locked_zones": locked_zones} if locked_zones else {}),
        **({"source_links": source_links} if source_links is not None else {}),
        **({"combine": combine_clean} if combine_clean is not None else {}),
    }


def _leaf(cx, cy, length, width, angle):
    upper = [(-length / 2 + length * i / 20, width / 2 * sin(pi * i / 20)) for i in range(21)]
    lower = [(-length / 2 + length * i / 20, -width / 2 * sin(pi * i / 20)) for i in range(19, 0, -1)]
    return translate(rotate(Polygon(upper + lower), angle, origin=(0, 0)), cx, cy)


def _stroke(points, width):
    return LineString(points).buffer(width / 2, quad_segs=8)


def _band_metal_ratios(geometry, width, height):
    """Metal share in bottom, middle and top horizontal thirds (panel origin top-left)."""
    band_h = height / 3.0
    band_area = width * band_h
    if band_area <= 0:
        return [0.0, 0.0, 0.0]
    # Note: y=0 is top in panel coordinates, y=height is bottom.
    top_ratio = geometry.intersection(box(0, 0, width, band_h)).area / band_area
    mid_ratio = geometry.intersection(box(0, band_h, width, 2 * band_h)).area / band_area
    bot_ratio = geometry.intersection(box(0, 2 * band_h, width, height)).area / band_area
    return [round(bot_ratio, 4), round(mid_ratio, 4), round(top_ratio, 4)]


def _generate_combined_bamboo(settings, spec):
    """Splice top and bottom bamboo compositions with a reconstructed horizontal tie rail."""
    width = float(settings.panel_width_mm)
    height = float(settings.panel_height_mm)
    border = spec["border_mm"]
    top_border = max(border, min(border * 1.4, height * 0.08))
    bottom_border = max(border, min(border * 1.6, height * 0.09))
    plate = box(0, 0, width, height)
    frame = plate.difference(box(border, top_border, width - border, height - bottom_border))

    opening_box = None
    opening_mode = spec.get("opening_mode", "leafless") if "opening_zone" in spec else None
    if "opening_zone" in spec:
        ox, oy, ow, oh = spec["opening_zone"]
        opening_box = box(ox, oy, ox + ow, oy + oh)

    comb = spec["combine"]
    split_y = round(height * comb["split_y_ratio"], 2)
    seam_w = comb["seam_width_mm"]
    seam_bar = _stroke([(0.0, split_y), (width, split_y)], seam_w)

    if opening_box is not None and opening_mode == "clear":
        if seam_bar.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(
                f"Le raccord horizontal (y = {split_y:g} mm) traverse la fenêtre entièrement vide {spec['opening_zone']} : "
                "déplacez la hauteur de coupe ou la fenêtre ; aucun raccord n’est coupé automatiquement."
            )
        if frame.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(f"Le cadre extérieur empiète sur la fenêtre entièrement vide {spec['opening_zone']}.")

    top_geom, top_report = generate_bamboo_composition(settings, comb["top"])
    bottom_geom, bottom_report = generate_bamboo_composition(settings, comb["bottom"])

    top_half = top_geom.intersection(box(0.0, 0.0, width, split_y))
    bottom_half = bottom_geom.intersection(box(0.0, split_y, width, height))

    parts = [frame, top_half, bottom_half, seam_bar]
    for lx, ly, lw, lh in spec.get("locked_zones", []):
        parts.append(box(lx, ly, lx + lw, ly + lh))
    merged = unary_union(parts).intersection(plate)

    # Prune severed floating leaf/twig fragments disconnected from the outer frame/seam rail.
    all_polys = polygons(merged)
    kept_polys = [p for p in all_polys if p.intersects(frame)]
    pruned_fragments = len(all_polys) - len(kept_polys)

    # Weld tiny seam-induced pinholes strictly inside the horizontal splice band.
    seam_band = box(0.0, max(0.0, split_y - seam_w * 0.8), width, min(height, split_y + seam_w * 0.8))
    filled_pinholes = 0
    cleaned_polys = []
    for poly in kept_polys:
        kept_holes = []
        for ring in poly.interiors:
            hole_poly = Polygon(ring)
            if (
                hole_poly.intersects(seam_band)
                and (opening_box is None or not hole_poly.intersects(opening_box))
                and hole_poly.buffer(-float(settings.hole_alert_mm) * 0.55).is_empty
            ):
                filled_pinholes += 1
                continue
            kept_holes.append(ring)
        cleaned_polys.append(Polygon(poly.exterior, kept_holes))

    result = normalize_geometry(unary_union(cleaned_polys).intersection(plate))
    if result.is_empty or result.area <= 0:
        raise InputError("La composition combinée est vide.")

    opening_metal_mm2 = float(result.intersection(opening_box).area) if opening_box is not None else 0.0
    if opening_box is not None and opening_mode == "clear" and opening_metal_mm2 > CLEAR_OPENING_AREA_TOLERANCE_MM2:
        raise InputError(
            f"La fenêtre entièrement vide {spec['opening_zone']} contient encore {opening_metal_mm2:.2f} mm² de métal "
            f"(tolérance {CLEAR_OPENING_AREA_TOLERANCE_MM2:g} mm²)."
        )

    metal_ratio = float(result.area / plate.area)
    bindings_y = sorted({*top_report["bindings_y_mm"], *bottom_report["bindings_y_mm"], split_y})
    report = {
        "generator": GENERATOR_ID,
        "generator_version": spec["generator_version"],
        "deterministic": True,
        "combined": True,
        "family": spec["family"],
        "layout": spec["layout"],
        "seed": spec["seed"],
        "dimensions_mm": [width, height],
        "canes": max(top_report["canes"], bottom_report["canes"]),
        "leaves": top_report["leaves"] + bottom_report["leaves"],
        "bindings_y_mm": bindings_y,
        "seam_y_mm": split_y,
        "seam_width_mm": seam_w,
        "split_y_ratio": comb["split_y_ratio"],
        "pruned_fragments": pruned_fragments,
        "filled_seam_pinholes": filled_pinholes,
        "connected_to_frame": True,
        "locked_zones_count": len(spec.get("locked_zones", [])),
        **({"opening_mode": opening_mode, "opening_zone_metal_mm2": round(opening_metal_mm2, 4)} if opening_box is not None else {}),
        "metal_ratio": round(metal_ratio, 4),
        "open_area_percent": round((1.0 - metal_ratio) * 100.0, 2),
        "band_metal_ratios": _band_metal_ratios(result, width, height),
        "normalized_sha256": digest(result.wkt),
        **({"source_links": spec["source_links"]} if "source_links" in spec else {}),
    }
    return result, report


def _in_dense_band(rel_y, dense_band):
    return (
        (dense_band == "top" and rel_y < 0.36)
        or (dense_band == "center" and 0.32 <= rel_y <= 0.68)
        or (dense_band == "bottom" and rel_y > 0.64)
    )


def _finalize_family_geometry(settings, spec, metal, plate, frame, opening_box, opening_mode, bindings_y, *, primary_count, detail_count):
    # Locked solid metal zones.
    for lx, ly, lw, lh in spec.get("locked_zones", []):
        metal.append(box(lx, ly, lx + lw, ly + lh))

    merged = unary_union(metal).intersection(plate)
    # Keep only components anchored to the outer frame (no floating islands).
    kept = [p for p in polygons(merged) if p.intersects(frame)]
    result = normalize_geometry(unary_union(kept).intersection(plate)) if kept else normalize_geometry(merged)
    if result.is_empty or result.area <= 0:
        raise InputError("La composition produite est vide.")

    opening_metal_mm2 = float(result.intersection(opening_box).area) if opening_box is not None else 0.0
    if opening_box is not None and opening_mode == "clear" and opening_metal_mm2 > CLEAR_OPENING_AREA_TOLERANCE_MM2:
        raise InputError(
            f"La fenêtre entièrement vide {spec['opening_zone']} contient encore {opening_metal_mm2:.2f} mm² de métal "
            f"(tolérance {CLEAR_OPENING_AREA_TOLERANCE_MM2:g} mm²)."
        )

    width = float(settings.panel_width_mm)
    height = float(settings.panel_height_mm)
    metal_ratio = float(result.area / plate.area)
    report = {
        "generator": f"oxypanel.composition.{spec['family']}",
        "generator_version": spec["generator_version"],
        "deterministic": True,
        "family": spec["family"],
        "layout": spec["layout"],
        "seed": spec["seed"],
        "dimensions_mm": [width, height],
        "canes": primary_count,
        "leaves": detail_count,
        "bindings_y_mm": bindings_y,
        "locked_zones_count": len(spec.get("locked_zones", [])),
        **({"opening_mode": opening_mode, "opening_zone_metal_mm2": round(opening_metal_mm2, 4)} if opening_box is not None else {}),
        "metal_ratio": round(metal_ratio, 4),
        "open_area_percent": round((1.0 - metal_ratio) * 100.0, 2),
        "band_metal_ratios": _band_metal_ratios(result, width, height),
        "normalized_sha256": digest(result.wkt),
        **({"source_links": spec["source_links"]} if "source_links" in spec else {}),
    }
    return result, report


def _generate_branches(settings, spec):
    """Organic branching compositions (single_trunk, twin_trees, continuous_canopy) anchored to the frame."""
    rng = Random(spec["seed"])
    width, height = float(settings.panel_width_mm), float(settings.panel_height_mm)
    border = spec["border_mm"]
    top_border = max(border, min(border * 1.4, height * 0.08))
    bottom_border = max(border, min(border * 1.6, height * 0.09))
    plate = box(0, 0, width, height)
    frame = plate.difference(box(border, top_border, width - border, height - bottom_border))
    metal = [frame]

    opening_box = None
    opening_mode = spec.get("opening_mode", "leafless") if "opening_zone" in spec else None
    if "opening_zone" in spec:
        ox, oy, ow, oh = spec["opening_zone"]
        opening_box = box(ox, oy, ox + ow, oy + oh)

    if opening_box is not None and opening_mode == "clear":
        if frame.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(f"Le cadre extérieur empiète sur la fenêtre entièrement vide {spec['opening_zone']}.")

    layout = spec["layout"]
    n = spec["cane_count"]
    trunk_w = max(spec["cane_width_mm"] * 1.15, float(settings.ligament_alert_mm) * 1.6)
    branch_w = max(spec["twig_width_mm"], float(settings.ligament_alert_mm) * 1.2)
    step = spec["node_step_mm"]
    dense_band = spec["dense_band"]

    if layout == "single_trunk":
        trunks_x = [width * (0.5 + 0.16 * spec["cluster_bias"] + rng.uniform(-0.06, 0.06))]
    elif layout == "twin_trees":
        trunks_x = [width * (0.28 + rng.uniform(-0.04, 0.04)), width * (0.72 + rng.uniform(-0.04, 0.04))]
    else:
        count = max(2, min(4, n // 2 + 1))
        trunks_x = [border + (width - 2 * border) * (i + 0.5) / count + rng.uniform(-12.0, 12.0) for i in range(count)]

    branches_placed = 0
    for tx in trunks_x:
        # Curved continuous trunk from bottom frame to top frame.
        pts = []
        for s in range(7):
            u = s / 6.0
            y = height - u * height
            sway = sin(u * pi * 1.6 + rng.uniform(-0.4, 0.4)) * width * (0.07 if layout != "single_trunk" else 0.1)
            x = max(border + trunk_w, min(width - border - trunk_w, tx + sway))
            pts.append((x, y))
        trunk_geom = _stroke(pts, trunk_w)
        if not (opening_box is not None and opening_mode == "clear" and trunk_geom.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2):
            metal.append(trunk_geom)

        # Tangent secondary bifurcations reaching frame edges so every branch is anchored at both ends.
        y = height - bottom_border - step * 0.45
        idx = 0
        while y > top_border + step * 0.25:
            rel_y = y / height
            in_dense = _in_dense_band(rel_y, dense_band)
            # Interpolate trunk x at y.
            u = max(0.0, min(1.0, (height - y) / height))
            seg_i = min(len(pts) - 2, int(u * (len(pts) - 1)))
            ax, ay = pts[seg_i]
            bx, by = pts[seg_i + 1]
            t_seg = (y - ay) / (by - ay) if abs(by - ay) > 1e-6 else 0.0
            cx = ax + t_seg * (bx - ax)

            sides = (-1, 1) if (in_dense or layout == "continuous_canopy") else (1 if idx % 2 == 0 else -1,)
            for side in sides:
                target_x = width - border * 0.5 if side > 0 else border * 0.5
                rise = step * (0.55 + 0.35 * rng.random())
                mid_x = cx + (target_x - cx) * 0.52
                mid_y = max(top_border * 0.6, y - rise * 0.42 + rng.uniform(-18.0, 18.0))
                end_y = max(top_border * 0.5, y - rise)
                b_geom = _stroke([(cx, y), (mid_x, mid_y), (target_x, end_y)], branch_w * (1.15 if in_dense else 1.0))
                if opening_box is not None and (
                    b_geom.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2
                    if opening_mode == "clear"
                    else b_geom.intersects(opening_box)
                ):
                    continue
                metal.append(b_geom)
                # Rounded fillet node at trunk bifurcation.
                metal.append(Point(cx, y).buffer(branch_w * 0.9, quad_segs=6))
                branches_placed += 1
            y -= step * (0.68 if in_dense else 0.95)
            idx += 1

    return _finalize_family_geometry(
        settings, spec, metal, plate, frame, opening_box, opening_mode, [],
        primary_count=len(trunks_x), detail_count=branches_placed,
    )


def _generate_foliage(settings, spec):
    """Organic foliage compositions (lower_masses, sparse_canopy, light_clearings) with rounded stem bases."""
    rng = Random(spec["seed"])
    width, height = float(settings.panel_width_mm), float(settings.panel_height_mm)
    border = spec["border_mm"]
    top_border = max(border, min(border * 1.4, height * 0.08))
    bottom_border = max(border, min(border * 1.6, height * 0.09))
    plate = box(0, 0, width, height)
    frame = plate.difference(box(border, top_border, width - border, height - bottom_border))
    metal = [frame]

    opening_box = None
    opening_mode = spec.get("opening_mode", "leafless") if "opening_zone" in spec else None
    if "opening_zone" in spec:
        ox, oy, ow, oh = spec["opening_zone"]
        opening_box = box(ox, oy, ox + ow, oy + oh)
    if opening_box is not None and opening_mode == "clear":
        if frame.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(f"Le cadre extérieur empiète sur la fenêtre entièrement vide {spec['opening_zone']}.")

    layout = spec["layout"]
    n = spec["cane_count"]
    stem_w = max(spec["twig_width_mm"] * 1.15, float(settings.ligament_alert_mm) * 1.35)
    leaf_len = spec["leaf_length_mm"] * (1.25 if layout == "lower_masses" else 0.95)
    leaf_w = spec["leaf_width_mm"] * (1.3 if layout == "lower_masses" else 1.0)
    step = spec["node_step_mm"]
    dense_band = spec["dense_band"]

    # Irregular light clearings avoided by leaves in 'light_clearings'.
    clearings = []
    if layout == "light_clearings":
        for _ in range(2):
            cx = border + (width - 2 * border) * rng.uniform(0.28, 0.72)
            cy = top_border + (height - top_border - bottom_border) * rng.uniform(0.24, 0.72)
            r = min(width, height) * rng.uniform(0.14, 0.2)
            clearings.append(Point(cx, cy).buffer(r, quad_segs=10))

    leaves_placed = 0
    for i in range(n):
        u = (i + 0.5) / n
        base_x = border + (width - 2 * border) * (0.12 + 0.76 * u)
        phase = rng.uniform(0.0, pi * 2.0)
        amp = (width - 2 * border) * (0.09 if layout != "sparse_canopy" else 0.06)
        pts = []
        for s in range(9):
            t = s / 8.0
            y = height * t
            x = max(border + stem_w, min(width - border - stem_w, base_x + sin(t * pi * 2.0 + phase) * amp))
            pts.append((x, y))
        stem = _stroke(pts, stem_w)
        if opening_box is not None and opening_mode == "clear" and stem.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            continue
        metal.append(stem)

        y = top_border + step * (0.35 + 0.25 * rng.random())
        idx = 0
        while y < height - bottom_border - step * 0.2:
            rel_y = y / height
            in_dense = _in_dense_band(rel_y, dense_band) or (layout == "lower_masses" and rel_y > 0.55)
            # Interpolate stem x
            seg = min(len(pts) - 2, int(rel_y * (len(pts) - 1)))
            sx = pts[seg][0] + (pts[seg + 1][0] - pts[seg][0]) * ((y - pts[seg][1]) / max(1e-6, pts[seg + 1][1] - pts[seg][1]))

            scale = 1.25 if (layout == "lower_masses" and rel_y > 0.55) else (0.78 if (layout == "sparse_canopy" and rel_y < 0.45) else 1.0)
            count = 2 if in_dense else 1
            for k in range(count):
                side = 1 if (idx + i + k) % 2 == 0 else -1
                ang = (-28.0 if side > 0 else 208.0) + rng.uniform(-22.0, 22.0)
                lx = sx + side * leaf_len * 0.48 * scale
                ly = y - leaf_w * 0.25 * (1 + k * 0.5)
                leaf = _leaf(lx, ly, leaf_len * scale, leaf_w * scale, ang)
                # Rounded stem-to-leaf root fillet so no sharp notch forms.
                rib = _stroke([(sx, y), (lx, ly)], max(stem_w * 0.85, float(settings.ligament_alert_mm) * 1.1))
                foot = Point(sx, y).buffer(stem_w * 0.8, quad_segs=6)
                piece = unary_union([leaf, rib, foot])
                if any(piece.intersects(c) for c in clearings):
                    continue
                if opening_box is not None and (
                    piece.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2
                    if opening_mode == "clear"
                    else piece.intersects(opening_box)
                ):
                    continue
                metal.append(piece)
                leaves_placed += 1
            y += step * (0.65 if in_dense else (1.15 if layout == "sparse_canopy" else 0.9))
            idx += 1

    # Add curved tie arches connecting stems to left/right frame (no straight rigid bar).
    for r in spec["binding_heights_ratio"]:
        by = round(height * r, 2)
        arch = _stroke(
            [(0.0, by), (width * 0.33, by - 18.0), (width * 0.67, by + 18.0), (width, by)],
            spec["binding_width_mm"] * 0.85,
        )
        if opening_box is not None and opening_mode == "clear" and arch.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(f"L’arche de liaison (y ≈ {by:g} mm) traverse la fenêtre entièrement vide {spec['opening_zone']}.")
        metal.append(arch)

    return _finalize_family_geometry(
        settings, spec, metal, plate, frame, opening_box, opening_mode, [round(height * r, 2) for r in spec["binding_heights_ratio"]],
        primary_count=n, detail_count=leaves_placed,
    )


def _generate_waves(settings, spec):
    """Flowing wave ribbon compositions (slow_swell, dual_rhythm, oblique_ribbons) joined at crests."""
    rng = Random(spec["seed"])
    width, height = float(settings.panel_width_mm), float(settings.panel_height_mm)
    border = spec["border_mm"]
    top_border = max(border, min(border * 1.4, height * 0.08))
    bottom_border = max(border, min(border * 1.6, height * 0.09))
    plate = box(0, 0, width, height)
    frame = plate.difference(box(border, top_border, width - border, height - bottom_border))
    metal = [frame]

    opening_box = None
    opening_mode = spec.get("opening_mode", "leafless") if "opening_zone" in spec else None
    if "opening_zone" in spec:
        ox, oy, ow, oh = spec["opening_zone"]
        opening_box = box(ox, oy, ox + ow, oy + oh)
    if opening_box is not None and opening_mode == "clear":
        if frame.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(f"Le cadre extérieur empiète sur la fenêtre entièrement vide {spec['opening_zone']}.")

    layout = spec["layout"]
    ribbon_w = max(spec["cane_width_mm"] * 0.9, float(settings.ligament_alert_mm) * 1.5)
    step = max(60.0, spec["node_step_mm"] * 0.72)
    dense_band = spec["dense_band"]
    phase0 = rng.uniform(0.0, pi * 2.0)

    ribbons = 0
    crest_ties = 0
    prev_pts = None
    y = top_border + step * 0.55
    idx = 0
    while y < height - bottom_border - step * 0.3:
        rel_y = y / height
        in_dense = _in_dense_band(rel_y, dense_band)
        amp = min(step * 0.34, height * 0.045) * (1.2 if layout == "slow_swell" else 0.95)
        tilt = (height * 0.14 if layout == "oblique_ribbons" else 0.0) * (1 if idx % 2 == 0 else -0.6)
        pts = []
        for s in range(17):
            u = s / 16.0
            x = u * width
            wave1 = sin(u * pi * (1.8 if layout == "slow_swell" else 2.6) + phase0 + idx * 0.55)
            wave2 = 0.45 * cos(u * pi * 4.4 - phase0 + idx * 0.9) if layout == "dual_rhythm" else 0.0
            wy = max(top_border * 0.5, min(height - bottom_border * 0.5, y + (wave1 + wave2) * amp + tilt * (u - 0.5)))
            pts.append((x, wy))
        r_geom = _stroke(pts, ribbon_w * (1.18 if in_dense else 1.0))
        if not (opening_box is not None and opening_mode == "clear" and r_geom.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2):
            metal.append(r_geom)
            ribbons += 1
            # Join neighbouring ribbons cleanly at a crest so no long unsupported ribbon/tongue forms.
            if prev_pts is not None:
                for k in (4, 12) if in_dense else (8,):
                    tie = _stroke([prev_pts[k], pts[k]], max(ribbon_w * 0.85, float(settings.ligament_alert_mm) * 1.3))
                    if not (opening_box is not None and opening_mode == "clear" and tie.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2):
                        metal.append(tie)
                        crest_ties += 1
            prev_pts = pts
        y += step * (0.68 if in_dense else 1.0)
        idx += 1

    return _finalize_family_geometry(
        settings, spec, metal, plate, frame, opening_box, opening_mode, [],
        primary_count=ribbons, detail_count=crest_ties,
    )


def _generate_lattice(settings, spec):
    """Architectural lattice compositions (regular_grid, local_gradient, direction_shift) with widened border nodes."""
    rng = Random(spec["seed"])
    width, height = float(settings.panel_width_mm), float(settings.panel_height_mm)
    border = spec["border_mm"]
    top_border = max(border, min(border * 1.4, height * 0.08))
    bottom_border = max(border, min(border * 1.6, height * 0.09))
    plate = box(0, 0, width, height)
    frame = plate.difference(box(border, top_border, width - border, height - bottom_border))
    metal = [frame]

    opening_box = None
    opening_mode = spec.get("opening_mode", "leafless") if "opening_zone" in spec else None
    if "opening_zone" in spec:
        ox, oy, ow, oh = spec["opening_zone"]
        opening_box = box(ox, oy, ox + ow, oy + oh)
    if opening_box is not None and opening_mode == "clear":
        if frame.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(f"Le cadre extérieur empiète sur la fenêtre entièrement vide {spec['opening_zone']}.")

    layout = spec["layout"]
    bar_w = max(spec["twig_width_mm"] * 0.95, float(settings.ligament_alert_mm) * 1.35)
    cols = max(3, min(7, spec["cane_count"]))
    rows = max(4, int(round(height / max(80.0, spec["node_step_mm"]))))
    dense_band = spec["dense_band"]
    jitter = rng.uniform(-0.1, 0.1)
    phase = rng.uniform(0.0, pi * 2.0)

    xs = [border + (width - 2 * border) * (i / cols) for i in range(cols + 1)]
    ys = []
    for j in range(rows + 1):
        u = j / rows
        if layout == "local_gradient":
            # Compress mesh spacing toward dense_band (default bottom), modulated by seed phase.
            target = 0.8 if dense_band in ("bottom", "none") else (0.2 if dense_band == "top" else 0.5)
            u = max(0.0, min(1.0, u + (0.12 + 0.05 * sin(phase)) * sin(pi * (u - target))))
        elif 0 < j < rows:
            u = max(0.05, min(0.95, u + 0.045 * sin(u * pi * 2.0 + phase)))
        ys.append(top_border + (height - top_border - bottom_border) * u)

    bars = 0
    nodes = 0
    for j in range(rows):
        rel_y = ((ys[j] + ys[j + 1]) * 0.5) / height
        in_dense = _in_dense_band(rel_y, dense_band)
        shift_dir = layout == "direction_shift" and rel_y > (0.45 + 0.1 * sin(phase))
        for i in range(cols):
            p00 = (xs[i], ys[j])
            p10 = (xs[i + 1], ys[j])
            p01 = (xs[i], ys[j + 1])
            p11 = (xs[i + 1], ys[j + 1])
            mid = ((xs[i] + xs[i + 1]) * 0.5 + jitter * (xs[i + 1] - xs[i]), (ys[j] + ys[j + 1]) * 0.5)

            if shift_dir:
                segs = [(p00, mid), (mid, p11), (p10, mid), (mid, p01), (p00, p10)]
            elif (i + j + spec["seed"]) % 3 == 0:
                segs = [(p00, p11), (p10, p01), (p00, p10)]
            else:
                segs = [(p00, p11), (p10, p01)]
            if in_dense and layout != "direction_shift":
                segs.append((p00, p10))
            for a, b in segs:
                seg_geom = _stroke([a, b], bar_w * (1.12 if in_dense else 1.0))
                if opening_box is not None and (
                    seg_geom.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2
                    if opening_mode == "clear"
                    else seg_geom.intersects(opening_box)
                ):
                    continue
                metal.append(seg_geom)
                bars += 1
            # Widen nodes near borders/posts for stiff attachment.
            if i == 0 or i == cols - 1:
                nx = xs[0] if i == 0 else xs[-1]
                node = Point(nx, ys[j]).buffer(bar_w * 0.95, quad_segs=6)
                if not (opening_box is not None and opening_mode == "clear" and node.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2):
                    metal.append(node)
                    nodes += 1

    return _finalize_family_geometry(
        settings, spec, metal, plate, frame, opening_box, opening_mode, [],
        primary_count=bars, detail_count=nodes,
    )


def generate_composition(settings, parameters):
    """Generate a deterministic, normalized panel geometry for any supported composition family."""
    spec = validate_composition(parameters, settings)
    if "combine" in spec:
        return _generate_combined_bamboo(settings, spec)
    if spec["family"] == "branches":
        return _generate_branches(settings, spec)
    if spec["family"] == "foliage":
        return _generate_foliage(settings, spec)
    if spec["family"] == "waves":
        return _generate_waves(settings, spec)
    if spec["family"] == "lattice":
        return _generate_lattice(settings, spec)
    return _generate_bamboo_only(settings, spec)


def generate_bamboo_composition(settings, parameters):
    """Backward-compatible entry point (supports all B6 families + B4 combinations)."""
    return generate_composition(settings, parameters)


def _generate_bamboo_only(settings, spec):
    """Generate a deterministic, normalized bamboo panel geometry and its reproducible report."""
    rng = Random(spec["seed"])
    width = float(settings.panel_width_mm)
    height = float(settings.panel_height_mm)
    border = spec["border_mm"]
    top_border = max(border, min(border * 1.4, height * 0.08))
    bottom_border = max(border, min(border * 1.6, height * 0.09))

    plate = box(0, 0, width, height)
    inner = box(border, top_border, width - border, height - bottom_border)
    metal = [plate.difference(inner)]

    # Opening window where foliage clusters are thinned/suppressed (v1/leafless) or kept completely clear (v2/clear).
    opening_box = None
    opening_mode = spec.get("opening_mode", "leafless") if "opening_zone" in spec else None
    if "opening_zone" in spec:
        ox, oy, ow, oh = spec["opening_zone"]
        opening_box = box(ox, oy, ox + ow, oy + oh)

    bindings_y = [round(height * r, 2) for r in spec["binding_heights_ratio"]]
    if opening_box is not None and opening_mode == "clear":
        # Never cut a horizontal binding automatically to satisfy an opening window.
        for by in bindings_y:
            binding_geom = _stroke([(0.0, by), (width, by)], spec["binding_width_mm"])
            if binding_geom.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
                raise InputError(
                    f"L’attache horizontale (y = {by:g} mm) traverse la fenêtre entièrement vide {spec['opening_zone']} : "
                    "déplacez la fenêtre ou les attaches ; aucune attache n’est coupée automatiquement."
                )
        if metal[0].intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(
                f"Le cadre extérieur empiète sur la fenêtre entièrement vide {spec['opening_zone']}."
            )

    # Compute cane base positions according to layout and cluster_bias.
    n = spec["cane_count"]
    span_x = width - 2 * border
    usable_left = border + span_x * 0.1
    usable_right = width - border - span_x * 0.1
    bias = spec["cluster_bias"]

    bases = []
    for i in range(n):
        t = (i + 0.5) / n
        if spec["layout"] == "offcenter_grove":
            # Pull stems toward one side determined by bias (default left if bias == 0).
            side = -1.0 if bias <= 0 else 1.0
            strength = 0.55 + 0.3 * abs(bias)
            u = t ** (1.0 + strength) if side < 0 else 1.0 - (1.0 - t) ** (1.0 + strength)
        elif spec["layout"] == "diagonal_opening":
            # Split canes to frame a diagonal light corridor.
            u = t * 0.42 if i < n // 2 else 0.58 + ((i - n // 2 + 0.5) / max(1, n - n // 2)) * 0.42
        else:
            # vertical_curtain
            u = t + bias * 0.12 * (1.0 - abs(2 * t - 1.0))
        jitter = rng.uniform(-0.04, 0.04) * span_x / max(1, n)
        x0 = max(usable_left, min(usable_right, usable_left + u * (usable_right - usable_left) + jitter))
        bases.append(x0)

    cane_w = spec["cane_width_mm"]
    twig_w = spec["twig_width_mm"]
    leaf_len = spec["leaf_length_mm"]
    leaf_w = spec["leaf_width_mm"]
    step = spec["node_step_mm"]
    dense_band = spec["dense_band"]

    leaves_placed = 0
    canes_placed = 0

    for i, base_x in enumerate(bases):
        if spec["layout"] == "diagonal_opening":
            slope = (0.06 if i < n // 2 else -0.06) + rng.uniform(-0.015, 0.015)
        else:
            slope = rng.uniform(-0.032, 0.032)

        def cane_x(y_val, bx=base_x, sl=slope):
            return bx + sl * (y_val - height / 2.0)

        cane_geom = _stroke([(cane_x(0.0), 0.0), (cane_x(height), height)], cane_w)
        if opening_box is not None and opening_mode == "clear":
            if cane_geom.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
                # Shift cane cleanly outside the clear opening window if room exists on either side.
                ox_min, _, ox_max, _ = opening_box.bounds
                pad = cane_w * 0.65 + 4.0
                left_candidate = ox_min - pad
                right_candidate = ox_max + pad
                chosen_x = None
                for cand in (left_candidate, right_candidate) if base_x <= (ox_min + ox_max) / 2 else (right_candidate, left_candidate):
                    if usable_left <= cand <= usable_right:
                        shifted = _stroke([(cand, 0.0), (cand, height)], cane_w)
                        if shifted.intersection(opening_box).area <= CLEAR_OPENING_AREA_TOLERANCE_MM2:
                            chosen_x = cand
                            slope = 0.0
                            cane_geom = shifted
                            break
                if chosen_x is None:
                    continue
                base_x = chosen_x

        metal.append(cane_geom)
        canes_placed += 1

        # Place nodal rings and foliage clusters along each cane.
        y = top_border + step * (0.45 + 0.25 * rng.random())
        idx = 0
        while y < height - bottom_border - step * 0.25:
            cx = cane_x(y, bx=base_x, sl=slope)
            collar = _stroke([(cx - cane_w * 0.65, y), (cx + cane_w * 0.65, y)], max(6.0, cane_w * 0.42))
            if not (opening_box is not None and opening_mode == "clear" and collar.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2):
                metal.append(collar)

            # Determine local density multiplier from dense_band (y=0 top, y=height bottom).
            rel_y = y / height
            in_dense = (
                (dense_band == "top" and rel_y < 0.36)
                or (dense_band == "center" and 0.32 <= rel_y <= 0.68)
                or (dense_band == "bottom" and rel_y > 0.64)
            )
            cluster_leaves = 2 if in_dense else 1

            for k in range(cluster_leaves):
                side = 1 if (idx + i + k) % 2 == 0 else -1
                twig_dx = side * (leaf_len * 0.62)
                twig_dy = -leaf_len * (0.45 + 0.15 * k)
                end = (cx + twig_dx, y + twig_dy)
                l_center = (end[0] + side * leaf_len * 0.22, end[1] - leaf_w * 0.35)
                angle = (-35.0 if side > 0 else 215.0) + rng.uniform(-10.0, 10.0)
                leaf_poly = _leaf(l_center[0], l_center[1], leaf_len, leaf_w, angle)
                twig_geom = _stroke([(cx, y), end], twig_w)

                # Respect deliberate opening window.
                if opening_box is not None and (
                    leaf_poly.intersects(opening_box)
                    or (opening_mode == "clear" and twig_geom.intersection(opening_box).area > CLEAR_OPENING_AREA_TOLERANCE_MM2)
                ):
                    continue
                # Avoid sliver next to bindings.
                if any(abs(l_center[1] - by) < spec["binding_width_mm"] * 0.85 for by in bindings_y):
                    continue
                metal.append(twig_geom)
                metal.append(leaf_poly)
                leaves_placed += 1

            local_step = step * (0.72 if in_dense else 1.0)
            y += local_step
            idx += 1

    # Horizontal bindings keep all canes structurally tied across the panel.
    for by in bindings_y:
        metal.append(_stroke([(0.0, by), (width, by)], spec["binding_width_mm"]))

    # Locked solid metal zones.
    for lx, ly, lw, lh in spec.get("locked_zones", []):
        metal.append(box(lx, ly, lx + lw, ly + lh))

    result = normalize_geometry(unary_union(metal).intersection(plate))
    if result.is_empty or result.area <= 0:
        raise InputError("La composition produite est vide.")

    opening_metal_mm2 = float(result.intersection(opening_box).area) if opening_box is not None else 0.0
    if opening_box is not None and opening_mode == "clear" and opening_metal_mm2 > CLEAR_OPENING_AREA_TOLERANCE_MM2:
        raise InputError(
            f"La fenêtre entièrement vide {spec['opening_zone']} contient encore {opening_metal_mm2:.2f} mm² de métal "
            f"(tolérance {CLEAR_OPENING_AREA_TOLERANCE_MM2:g} mm²)."
        )

    metal_ratio = float(result.area / plate.area)
    report = {
        "generator": GENERATOR_ID,
        "generator_version": spec["generator_version"],
        "deterministic": True,
        "family": spec["family"],
        "layout": spec["layout"],
        "seed": spec["seed"],
        "dimensions_mm": [width, height],
        "canes": canes_placed,
        "leaves": leaves_placed,
        "bindings_y_mm": bindings_y,
        "locked_zones_count": len(spec.get("locked_zones", [])),
        **({"opening_mode": opening_mode, "opening_zone_metal_mm2": round(opening_metal_mm2, 4)} if opening_box is not None else {}),
        "metal_ratio": round(metal_ratio, 4),
        "open_area_percent": round((1.0 - metal_ratio) * 100.0, 2),
        "band_metal_ratios": _band_metal_ratios(result, width, height),
        "normalized_sha256": digest(result.wkt),
        **({"source_links": spec["source_links"]} if "source_links" in spec else {}),
    }
    return result, report
