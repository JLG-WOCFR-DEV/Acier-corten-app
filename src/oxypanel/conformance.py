"""Mise en conformité laser d'un dessin matriciel (PNG) en millimètres.

Un générateur d'images ne connaît ni l'échelle ni les seuils de découpe : on ne lui demande donc
pas de les respecter. Le PNG est binarisé, vectorisé par le convertisseur de l'application, mis à
l'échelle du panneau, puis ramené par des opérations morphologiques aux seuils du brief :

* bordure pleine au moins aussi large que celle du brief ;
* ouvertures et écarts plus étroits que le seuil d'ouverture fermés ;
* métal plus fin que le pont minimal : tiges allongées élargies, pointes et poussières arrondies ;
* métal flottant : poussières supprimées, morceaux plus grands reliés au reste par un pont.

Chaque tour est jugé par le contrôle de découpe de l'application (`check_svg`), jamais par ce
module : le résultat n'est « conforme » que si ce contrôle ne remonte plus aucun constat de
découpe. Les écarts au dessin d'origine sont mesurés et rendus, pas cachés.
"""

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageOps, UnidentifiedImageError
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from .geometry import analysis_rules, polygons
from .model import InputError
from .verdict import CODES

MAX_SIDE_PX = 2000
MAX_FALLBACK_RUNS = 50_000
FALLBACK_INSET_PX = 0.01
# A whole pixel: below it, every slanted edge keeps the pixel steps and the laser would follow each of them.
FALLBACK_SIMPLIFY_PX = 1.0
MIN_INK, MAX_INK = 0.02, 0.98
# Constats qui décident de la forme découpée ; les autres (rigidité, planéité, stock) sont rapportés.
GEOMETRY_CODES = (CODES["cutting"] | {"PROTECTED_ZONE_CUT"}) - {"BRIEF_SETTINGS_CHANGED"}
# (marge sur les seuils, élargir aussi les bandes longues) : on ne grossit que ce que le contrôle réclame.
ROUNDS = ((1.02, False), (1.02, True), (1.08, True), (1.16, True), (1.3, True))
LOCAL_MARGINS = (1.08, 1.16, 1.3)
RESOLUTION = 16
LOCAL_STEPS = 3
LOCAL_RADIUS_MM = 25.0
REFINE_OPENINGS = {"CLOSE_CUTS", "CLOSE_CUTS_MORE", "EROSION_DISCONNECTION", "THIN_METAL"}
SMALL_OPENINGS = {"CUTOUT_NECK", "CUTOUT_TIP", "SMALL_CUTOUT"}
EXTRA_RETOUCH_FRACTION = 0.025


# Aire en deçà de laquelle un métal détaché n'est qu'un reste de tracé, en pixels de l'image.
SPECK_PIXELS = 12


def _otsu(gray):
    counts = np.bincount(gray.ravel(), minlength=256).astype(float)
    total = counts.sum()
    levels = np.arange(256)
    weight = np.cumsum(counts)
    mean = np.cumsum(counts * levels)
    between = np.zeros(256)
    valid = (weight > 0) & (weight < total)
    between[valid] = (mean[-1] * weight[valid] - mean[valid] * total) ** 2 / (weight[valid] * (total - weight[valid]))
    return int(np.argmax(between))


def threshold_for_metal_share(gray, target_share, *, black_is_metal=True, mask=None, prefer=128):
    """Integer threshold in [8..247] whose metal fraction best matches ``target_share`` (Flux-inspired)."""
    sample = gray[mask] if mask is not None and np.any(mask) else gray.ravel()
    total = float(sample.size)
    if total <= 0.0:
        return int(prefer)
    counts = np.bincount(sample, minlength=256).astype(float)
    cdf = np.cumsum(counts) / total
    levels = np.arange(8, 248)
    shares = cdf[levels] if black_is_metal else 1.0 - cdf[levels]
    errors = np.abs(shares - float(target_share))
    best_err = float(errors.min())
    # Break exact/near ties by staying closest to ``prefer`` (e.g. Otsu on clean 0/255 binary images).
    tied = levels[errors <= best_err + 1e-9]
    return int(tied[int(np.argmin(np.abs(tied - int(prefer))))])


def binarize(source, target, threshold=None, black_is_metal=True, *, target_share=None, reference_mask=None):
    """Image noir et blanc prête à vectoriser ; renvoie (largeur px, hauteur px, seuil, part de métal)."""
    try:
        with Image.open(source) as image:
            image.load()
            if image.width * image.height > 40_000_000:
                raise InputError("Image trop grande.", code="raster_invalid")
            rgba = image.convert("RGBA")
    except (UnidentifiedImageError, OSError) as error:
        raise InputError("Fichier image illisible.", code="raster_invalid") from error
    white = Image.new("RGBA", rgba.size, "white")
    gray = ImageOps.grayscale(Image.alpha_composite(white, rgba))
    if max(gray.size) > MAX_SIDE_PX:
        ratio = MAX_SIDE_PX / max(gray.size)
        gray = gray.resize((max(1, round(gray.width * ratio)), max(1, round(gray.height * ratio))), Image.LANCZOS)
    pixels = np.asarray(gray)
    if threshold is not None:
        level = int(threshold)
    else:
        level = _otsu(pixels)
        if target_share is not None and 0.0 < float(target_share) < 1.0:
            ref = None
            if callable(reference_mask):
                ref = reference_mask(pixels.shape[0], pixels.shape[1])
            elif reference_mask is not None and reference_mask.shape == pixels.shape:
                ref = reference_mask
            sample = pixels[ref] if ref is not None and np.any(ref) else pixels.ravel()
            otsu_share = float((sample <= level).mean() if black_is_metal else (sample > level).mean())
            # Never mask an inverted-polarity image: only calibrate when Otsu agrees on polarity within 25 pts.
            if abs(otsu_share - float(target_share)) <= 0.25:
                calibrated = threshold_for_metal_share(
                    pixels, float(target_share), black_is_metal=black_is_metal, mask=ref, prefer=level
                )
                cal_share = float((sample <= calibrated).mean() if black_is_metal else (sample > calibrated).mean())
                if abs(cal_share - float(target_share)) < abs(otsu_share - float(target_share)) - 1e-6:
                    level = calibrated
    metal = pixels <= level if black_is_metal else pixels > level
    share = float(metal.mean())
    if not MIN_INK <= share <= MAX_INK:
        raise InputError(
            "L'image n'est pas un dessin noir et blanc exploitable (métal : "
            f"{share:.0%} de la surface). Vérifiez le sens noir = métal.",
            code="raster_invalid",
        )
    Image.fromarray(np.where(metal, 0, 255).astype(np.uint8)).save(target)
    return gray.width, gray.height, level, share


def vectorize_mask(mask_png, workdir):
    """Trace the mask, cleaned as little as needed; follow its pixels only when no cleaned mask can be traced."""
    from .raster import vectorize
    from .svg import read_svg, write_svg

    with Image.open(mask_png) as image:
        width, height = image.size
    target = Path(workdir) / "trace.svg"
    try:
        traced = vectorize(mask_png, target, 128, True, repair=True)
    except InputError as error:
        if error.code != "vectorization_output":
            raise
        with Image.open(mask_png) as image:
            metal = np.asarray(image.convert("L")) == 0
        # Trace black runs as rectangles bounded by pixel edges.
        rows, edges = np.nonzero(np.diff(np.pad(metal, ((0, 0), (1, 1))), axis=1))
        if len(edges) // 2 > MAX_FALLBACK_RUNS:
            raise InputError(
                f"Le masque dépasse les {MAX_FALLBACK_RUNS} segments du tracé de secours.",
                code="vectorization_output",
            ) from error
        starts = rows[::2]
        original = shapely.union_all(shapely.box(edges[::2], starts, edges[1::2], starts + 1))
        # A tiny inset separates contacts at a single corner before SVG verification.
        shape = original.buffer(-FALLBACK_INSET_PX, join_style="mitre").simplify(FALLBACK_SIMPLIFY_PX)
        write_svg(target, shape, width, height, units="px")
        provenance = {
            "method": "pixel_runs",
            "vtracer_error": str(error),
            "inset_px": FALLBACK_INSET_PX,
            "simplification_px": FALLBACK_SIMPLIFY_PX,
            "changed_area_percent_of_mask": round(
                100 * original.symmetric_difference(shape).area / (width * height), 3
            ),
        }
    else:
        provenance = {
            "method": "vtracer",
            **({"mask_repair": traced["mask_repair"]} if "mask_repair" in traced else {}),
        }
    return read_svg(target, width, height, 0.001), width, height, provenance


def fit(geometry, px_width, px_height, spec):
    """Place le dessin dans le panneau : étiré si les proportions diffèrent de moins de 5 %,
    sinon mis à l'échelle sans déformation et centré."""
    width, height = spec["width_mm"], spec["height_mm"]
    mismatch = abs((px_width / px_height) / (width / height) - 1)
    if mismatch <= 0.05:
        sx, sy, dx, dy = width / px_width, height / px_height, 0.0, 0.0
        mode = "stretch" if mismatch > 1e-6 else "exact"
    else:
        sx = sy = min(width / px_width, height / px_height)
        dx, dy = (width - px_width * sx) / 2, (height - px_height * sy) / 2
        mode = "contain"
    placed = affinity.affine_transform(geometry, [sx, 0, 0, sy, dx, dy])
    return placed, {"mode": mode, "aspect_mismatch_percent": round(mismatch * 100, 2), "scale_mm_per_px": [sx, sy]}


def _clean(geometry):
    if geometry.is_empty:
        return geometry
    geometry = shapely.make_valid(geometry) if not geometry.is_valid else geometry
    parts = [p for p in polygons(geometry) if p.area > 1e-6]
    return unary_union(parts) if parts else Polygon()


def _closing(geometry, radius):
    return geometry.buffer(radius, RESOLUTION).buffer(-radius, RESOLUTION)


def _opening(geometry, radius):
    return geometry.buffer(-radius, RESOLUTION).buffer(radius, RESOLUTION)


def _length(piece):
    rectangle = piece.minimum_rotated_rectangle
    if rectangle.geom_type != "Polygon":
        return 0.0
    points = list(rectangle.exterior.coords)
    sides = [math.dist(points[i], points[i + 1]) for i in range(2)]
    return max(sides)


def widen_stems(geometry, minimum, margin, long_bridge=None):
    """Élargit les tiges allongées plus fines que le pont minimal, puis, si le contrôle des ponts longs
    est donné, les bandes de plus de `length_mm` plus fines que son seuil. Renvoie (géométrie, nombre)."""
    passes = [(minimum, minimum)]
    if long_bridge:
        passes.append((long_bridge["threshold_mm"], long_bridge["length_mm"]))
    count = 0
    for target, shortest in passes:
        thin = geometry.difference(_opening(geometry, target * margin / 2))
        grown = []
        for piece in polygons(thin):
            width = 2 * piece.area / piece.length if piece.length else 0
            if width < 0.1 * minimum or _length(piece) < shortest:
                continue
            # Un peu plus large que le seuil de l'ouverture qui suit, sinon elle reprendrait la tige.
            grown.append(piece.buffer(max(0.0, (target * margin * 1.06 - width) / 2) + 1e-6, RESOLUTION))
            count += 1
        if grown:
            geometry = _clean(unary_union([geometry, *grown]))
    return geometry, count


def without_specks(geometry, scale, required=None):
    """Retire le métal flottant de moins de douze pixels : un reste de tracé, qui tomberait à la découpe.

    Un pont ne peut pas s'y ancrer ; le garder laisserait un îlot impossible à relier. Le métal
    demandé par le brief (`required`) reste, quelle que soit sa taille."""
    parts = polygons(geometry)
    if len(parts) < 2:
        return geometry, 0
    main = max(parts, key=lambda p: p.area)
    kept = [p for p in parts if p is main or p.area >= SPECK_PIXELS * scale**2
            or required is not None and p.intersects(required)]
    return (geometry, 0) if len(kept) == len(parts) else (unary_union(kept), len(parts) - len(kept))


def connect(geometry, frame, minimum, long_bridge, dust_area, margin):
    """Supprime les poussières et relie chaque morceau flottant au reste par un pont droit."""
    removed = bridges = 0
    for _ in range(200):
        parts = polygons(geometry)
        main_parts = [p for p in parts if p.intersects(frame)]
        floating = [p for p in parts if not p.intersects(frame)]
        if not floating:
            break
        main = unary_union(main_parts)
        nearest = min(floating, key=lambda p: p.distance(main))
        if nearest.area < dust_area:
            geometry = geometry.difference(nearest.buffer(1e-6))
            removed += 1
            continue
        line = shapely.shortest_line(nearest, main)
        if line.length == 0:
            geometry = unary_union([geometry, nearest.buffer(1e-3)])
            continue
        wide = long_bridge["threshold_mm"] if line.length > 0.8 * long_bridge["length_mm"] else minimum
        (x0, y0), (x1, y1) = line.coords[0], line.coords[-1]
        ux, uy = (x1 - x0) / line.length, (y1 - y0) / line.length
        overlap = 0.75  # le pont entre un peu dans chaque morceau : deux contours tangents ne se rejoignent pas
        link = LineString([(x0 - ux * overlap, y0 - uy * overlap), (x1 + ux * overlap, y1 + uy * overlap)])
        before = len(floating)
        geometry = _clean(unary_union([geometry, link.buffer(wide * margin / 2, RESOLUTION, cap_style="flat")]))
        bridges += 1
        if len([p for p in polygons(geometry) if not p.intersects(frame)]) >= before:
            break
    return geometry, removed, bridges


def _padded(shape, panel, operations):
    """Opérations morphologiques où l'extérieur du panneau compte comme du métal : ni les coins
    ni les bords du panneau ne sont arrondis ou rongés, seul l'intérieur du dessin l'est."""
    x0, y0, x1, y1 = panel.bounds
    margin = 40.0
    wall = box(x0 - margin, y0 - margin, x1 + margin, y1 + margin).difference(panel)
    shape = _clean(unary_union([shape, wall]))
    for operation in operations:
        shape = _clean(operation(shape))
    return _clean(shape.intersection(panel))


def enforce(geometry, spec, rules, margin, long_pass=False):
    """Un tour de mise en conformité à `margin` fois les seuils du contrôle."""
    width, height = spec["width_mm"], spec["height_mm"]
    panel = box(0, 0, width, height)
    border = min(spec["border_mm"], width / 2, height / 2)
    frame = panel.difference(box(border, border, width - border, height - border))
    bridge = rules["bridges"]["threshold_mm"]
    opening = rules["holes"]["threshold_mm"]
    stats = {}

    def close(g):
        return _closing(g, opening * margin / 2)

    shape = _clean(unary_union([geometry.intersection(panel), frame]))
    shape = _padded(shape, panel, [close])

    def widen(g):
        grown, stats["stems_widened"] = widen_stems(g, bridge, margin, rules["long_bridges"] if long_pass else None)
        return grown

    shape = _padded(shape, panel, [widen, lambda g: _opening(g, bridge * margin / 2), close])
    dust = math.pi * (bridge / 2) ** 2 * 2
    shape, stats["islands_removed"], stats["bridges_added"] = connect(
        shape, frame, bridge, rules["long_bridges"], dust, margin
    )
    shape = _padded(shape, panel, [close])
    shape = _clean(unary_union([shape, frame]).simplify(0.02, preserve_topology=True).intersection(panel))
    return shape, stats


def _hot_spots(check, radius):
    spots = []
    for f in check["findings"]:
        if f["code"] not in GEOMETRY_CODES:
            continue
        if f.get("position_mm"):
            spots.append(Point(f["position_mm"]).buffer(radius))
        elif f.get("cluster_bounds_mm"):
            x0, y0, x1, y1 = f["cluster_bounds_mm"]
            spots.append(box(x0, y0, x1, y1).buffer(radius))
    return unary_union(spots)


def simplify_locally(shape, hot, spec, rules, margin):
    """Dernier recours autour des constats qui restent : le détail trop fin pour ce panneau est fondu
    (écarts fermés, métal fin arrondi) dans la seule zone concernée ; le reste du dessin ne bouge pas."""
    panel = box(0, 0, spec["width_mm"], spec["height_mm"])
    radius = rules["bridges"]["threshold_mm"] * margin / 2
    merged = _padded(shape, panel, [lambda g: _closing(g, radius), lambda g: _opening(g, radius)])
    return _clean(unary_union([shape.difference(hot), merged.intersection(hot)]).buffer(0))


def _codes(check):
    return sorted({f["code"] for f in check["findings"] if f["code"] in GEOMETRY_CODES or f["severity"] == "error"})


def _write(geometry, spec):
    from .svg import write_svg

    with tempfile.TemporaryDirectory(prefix="acier-conform-") as directory:
        path = Path(directory) / "motif.svg"
        return write_svg(path, geometry, spec["width_mm"], spec["height_mm"])


def _space_openings(shape, rules):
    """Keep the larger openings and trim the neighbouring openings only where they get too close."""
    (part,) = polygons(shape)
    spacing = rules["bridges"]["threshold_mm"] + 0.12
    inside = Polygon(part.exterior).buffer(-(rules["borders"]["threshold_mm"] + 0.12))
    holes = sorted((Polygon(ring) for ring in part.interiors), key=lambda cut: (-cut.area, cut.bounds))
    spaced, exclusions = [], []
    for hole in holes:
        hole = hole.intersection(inside)
        for exclusion in exclusions:
            if hole.intersects(exclusion):
                hole = hole.difference(exclusion)
        if not hole.is_empty:
            spaced.append(hole)
            exclusions.append(hole.buffer(spacing))
    return Polygon(part.exterior).difference(unary_union(spaced))


def _fill_efficient_opening(shape, finding):
    """Remove as much cut length from the hot window as possible per mm² of lost opening."""
    x, y = finding["position_mm"]
    evidence = finding["evidence"]
    u, v = evidence["window_width_mm"] / 2, evidence["window_height_mm"] / 2
    window = box(x - u, y - v, x + u, y + v)
    holes = [Polygon(ring) for part in polygons(shape) for ring in part.interiors]
    ranked = [(hole.boundary.intersection(window).length / hole.area, hole) for hole in holes]
    value, hole = max(ranked, key=lambda pair: pair[0], default=(0, None))
    return shape.union(hole) if value > 0 else shape


def _can_repair_density(finding):
    return finding["code"] == "CUT_DENSITY" and finding["evidence"].get("rule_status") == "confirmed"


def _regular_openings(shape, check, spec, workshop):
    """Shorten a repeated pattern's cut perimeter while retaining the pitch and every opening."""
    from .cutting_workflow import check_svg

    if not check["findings"] or not all(map(_can_repair_density, check["findings"])) or shape.geom_type != "Polygon":
        return None
    holes = [Polygon(ring) for ring in shape.interiors]
    if len(holes) < 8 or any(h.area < 0.90 * h.convex_hull.area for h in holes):
        return None
    areas = np.array([h.area for h in holes])
    median = np.median(areas)
    if np.count_nonzero(abs(areas - median) < median * 0.25) < len(holes) / 2:
        return None

    rounded = []
    for hole in holes:
        radius = 0.55 * shapely.maximum_inscribed_circle(hole, tolerance=0.1).length
        rounded.append(_opening(hole, radius))
    panel_area = spec["width_mm"] * spec["height_mm"]
    limit = check["metrics"]["flatness"]["cut_density_limit_m_per_m2"]
    best = None
    for ratio in (1.0, 0.96, 0.92, 0.90, 0.88, 0.86):
        cuts = [affinity.scale(r, ratio, ratio, origin=h.centroid).simplify(0.07) for r, h in zip(rounded, holes)]
        candidate = Polygon(shape.exterior).difference(unary_union(cuts))
        changed = candidate.symmetric_difference(shape).area / panel_area
        if changed > 0.135 or candidate.geom_type != "Polygon" or len(candidate.interiors) != len(holes):
            break
        svg = _write(candidate, spec)
        try:
            result = check_svg(svg, spec, workshop)
        except InputError:
            continue
        if not result["findings"]:
            density = result["metrics"]["flatness"]["max_local_cut_density_m_per_m2"]
            if best is None or density <= 0.95 * limit:
                best = candidate, svg, result, round(100 * changed, 2)
            if density <= 0.95 * limit:
                break
    return best


def _targeted_refinement(shape, check, panel, rules, spec, workshop):
    """Try small additive repairs on a connected panel and keep the best verified candidate."""
    if not (set(_codes(check)) & REFINE_OPENINGS) or len(polygons(shape)) != 1:
        return None
    from .cutting_workflow import check_svg

    starting_shape = shape
    flatness = check["metrics"]["flatness"]
    deficit = panel.area * max(0.0, flatness["open_percent"] - flatness["max_open_percent"]) / 100
    allowed = deficit + EXTRA_RETOUCH_FRACTION * panel.area
    bridge = rules["bridges"]["threshold_mm"]
    opening_radius = rules["holes"]["threshold_mm"] * 0.58

    def score(result):
        geometry, thermal = 0, 0
        for finding in result["findings"]:
            code = finding["code"]
            geometry += code in GEOMETRY_CODES or finding["severity"] == "error"
            thermal += code == "OPEN_AREA" or _can_repair_density(finding)
        return geometry, thermal

    best_score = (*score(check), 0.0)
    best = None

    def evaluate(candidate):
        nonlocal best, best_score
        candidate = shapely.set_precision(candidate, 0.0001).intersection(panel)
        changed = candidate.symmetric_difference(starting_shape).area
        if changed > allowed or len(polygons(candidate)) != 1:
            return None
        svg = _write(candidate, spec)
        try:
            result = check_svg(svg, spec, workshop)
        except InputError:
            return None
        key = (*score(result), changed)
        if key < best_score:
            best_score = key
            best = candidate, svg, result, round(100 * changed / panel.area, 2)
        return candidate, result

    def inner_length(polygon):
        return max(1.0, polygon.length - polygon.exterior.length)

    offset = min(bridge / 4.0, 0.8 * deficit / inner_length(shape))
    if offset:
        shape = shape.buffer(offset).intersection(panel).simplify(0.04)
    shape = _space_openings(shape, rules)
    if offset:
        shape = _padded(shape, panel, [lambda value: _closing(value, opening_radius)])
    current = evaluate(shape.simplify(0.06) if offset else shape)
    for _ in range(12):
        if current is None or score(current[1]) == (0, 0):
            break
        shape, check = current
        findings = {finding["code"]: finding for finding in reversed(check["findings"])}
        if "CUT_DENSITY" in findings and _can_repair_density(findings["CUT_DENSITY"]):
            candidate = _fill_efficient_opening(shape, findings["CUT_DENSITY"])
            if candidate.equals(shape):
                break
        elif "OPEN_AREA" in findings or findings.keys() & (REFINE_OPENINGS | SMALL_OPENINGS):
            candidate = shape
            if "OPEN_AREA" in findings:
                info = findings["OPEN_AREA"]["evidence"]
                missing = panel.area * (info["open_area_percent"] - info["threshold_percent"]) / 100
                extra = min(bridge / 16.0, missing / inner_length(shape) + 0.035)
                candidate = shape.buffer(extra).intersection(panel).simplify(0.03)
            candidate = _space_openings(candidate, rules)
            if findings.keys() & SMALL_OPENINGS:
                candidate = _padded(candidate, panel, [lambda value: _closing(value, opening_radius)]).simplify(0.06)
        else:
            break
        if candidate.equals(shape):
            break
        current = evaluate(candidate)
    return best


def local_attachments(raw, spec, workshop=None):
    """Add the requested frame, links to floating metal and reinforcement at measured necks only."""
    from .cutting_workflow import validate_spec, check_svg, metal_frame, required_metal

    rules = analysis_rules(validate_spec(spec), workshop=workshop, brief=spec)
    w, h = spec["width_mm"], spec["height_mm"]
    panel = box(0, 0, w, h)
    border = spec["border_mm"]
    frame = metal_frame(w, h, border)
    baseline = _clean(raw.intersection(panel).union(frame))
    width = rules["bridges"]["threshold_mm"]
    # Ignore sub-pixel debris, but retain free leaf tips and narrow white passages.
    shape, removed, links = connect(baseline, frame, width, rules["long_bridges"],
                                    spec["tolerance_mm"] ** 2, 1.02)
    shape = _clean(shape.intersection(panel))
    findings = check_svg(_write(shape, spec), spec, workshop)["findings"]
    patches = []
    for finding in findings:
        measured = finding["evidence"].get("measured_width_mm")
        if finding["code"] != "THIN_METAL" or measured is None or measured >= width:
            continue
        centre = Point(finding["position_mm"])
        patch = centre.buffer(width * 0.51)
        # Reinforce only the two banks of this neck. Avoid merging an adjacent leaf.
        if len(polygons(shape.intersection(patch))) == 1:
            patches.append(patch)
    shape = _clean(unary_union([shape, *patches]).intersection(panel)).union(required_metal(spec))
    svg = _write(shape, spec)
    check = check_svg(svg, spec, workshop)
    codes = _codes(check)
    report = dict(before_codes=_codes(check_svg(_write(raw, spec), spec, workshop)), rounds=[],
                  accepted=not codes, remaining_codes=codes, bridges_added=links,
                  islands_removed=removed, stems_widened=len(patches),
                  frame_added_mm2=round(frame.difference(raw).area, 2),
                  changed_area_percent=round(100 * shape.symmetric_difference(baseline).area / max(baseline.area, 1e-9), 2),
                  max_deviation_mm=round(shape.boundary.hausdorff_distance(baseline.boundary), 2))
    return shape, svg, check, report


def repair_summary(report):
    """What a repair changed, short enough to keep in the brief and to tell the user."""
    if report.get("photo_review_required"):
        return {"status": "photo_review_required", "before_codes": report.get("before_codes", [])}
    keys = ("frame_added_mm2", "before_codes", "remaining_codes", "bridges_added", "islands_removed", "stems_widened",
            "changed_area_percent", "max_deviation_mm")
    return {"status": "applied", **{key: report[key] for key in keys if key in report}}


def describe_repair(summary):
    """Phrase lue par l'utilisateur après l'import d'un masque retouché."""
    if summary["status"] != "applied":
        return ("Raccords locaux non appliqués : la résolution de l'image ne permet pas de juger ses détails fins. "
                "Le dessin est importé tel quel, à vérifier.")
    count = lambda n, one, many: f"{n} {one if n == 1 else many}"  # noqa: E731
    parts = [count(summary.get("bridges_added", 0), "pont ajouté", "ponts ajoutés"),
             count(summary.get("stems_widened", 0), "col renforcé", "cols renforcés")]
    if summary.get("islands_removed"):
        parts.append(count(summary["islands_removed"], "poussière retirée", "poussières retirées"))
    changed = f"{summary.get('changed_area_percent', 0):g}".replace(".", ",")
    deviation = f"{summary.get('max_deviation_mm', 0):g}".replace(".", ",")
    remaining = summary.get("remaining_codes") or []
    frame_area = summary.get("frame_added_mm2")
    frame_label = "cadre pris en compte"
    if frame_area is not None:
        frame_label = (f"cadre complété (+{frame_area:g} mm²)".replace(".", ",") if frame_area else "cadre déjà présent")
    return (f"Raccords locaux appliqués : {frame_label}, {', '.join(parts)} ; {changed} % du métal modifié après prise en compte du cadre, "
            f"écart maximal {deviation} mm. "
            + ("Aucun constat de découpe restant." if not remaining
               else "Constats de découpe restants à traiter : " + ", ".join(remaining) + "."))


def describe_specks(count):
    """Phrase lue après l'import, quand des restes de tracé ont été retirés."""
    return ("1 poussière de métal flottante retirée (moins de 12 pixels)." if count == 1
            else f"{count} poussières de métal flottantes retirées (moins de 12 pixels chacune).")


def describe_mask_repair(repair, scale):
    """Phrase lue après l'import, quand le masque a été nettoyé pour être tracé."""
    detail = f"{repair['detail_px'] * scale:.2g}".replace(".", ",")
    return (f"Image nettoyée avant le tracé : les détails de moins de {detail} mm ont pu disparaître ou se boucher. "
            "Comparez les contours à l'image.")


def _unchanged(raw, svg, check, report):
    codes = _codes(check)
    return raw, svg, check, dict(report, accepted=not codes, remaining_codes=codes,
        margin=0, local_simplifications=0, bridges_added=0, islands_removed=0, stems_widened=0,
        changed_area_percent=0, max_deviation_mm=0, metal_area_mm2=round(raw.area, 1))


def conform_geometry(raw, spec, workshop=None, *, max_rounds=len(ROUNDS)):
    """Ramène une géométrie en mm aux seuils du brief. Renvoie (géométrie, svg, contrôle, rapport)."""
    from .cutting_workflow import check_svg, validate_spec

    settings = validate_spec(spec)
    rules = analysis_rules(settings, workshop=workshop, brief=spec)
    panel = box(0, 0, spec["width_mm"], spec["height_mm"])
    raw = _clean(raw.intersection(panel))
    border = min(spec["border_mm"], spec["width_mm"] / 2, spec["height_mm"] / 2)
    frame = panel.difference(box(border, border, spec["width_mm"] - border, spec["height_mm"] - border))
    baseline = _clean(unary_union([raw, frame]))
    before = check_svg(_write(raw, spec), spec, workshop)
    report = {
        "before_codes": _codes(before),
        "rounds": [],
        "thresholds_mm": {
            "bridge": rules["bridges"]["threshold_mm"],
            "opening": rules["holes"]["threshold_mm"],
            "long_bridge": rules["long_bridges"]["threshold_mm"],
        },
    }
    if (not _codes(before) and any(f["code"] == "CUT_DENSITY" for f in before["findings"])
            and not any(map(_can_repair_density, before["findings"]))):
        return _unchanged(raw, _write(raw, spec), before, report)
    best = None
    for margin, long_pass in ROUNDS[:max_rounds]:
        shape, stats = enforce(raw, spec, rules, margin, long_pass)
        svg = _write(shape, spec)
        check = check_svg(svg, spec, workshop)
        codes = _codes(check)
        report["rounds"].append({"margin": margin, "long_bridges": long_pass, "remaining_codes": codes, **stats})
        if best is None or len(codes) < len(best[3]):
            best = (shape, svg, check, codes, margin, stats)
        if not codes:
            break
    local = 0
    while best[3] and local < LOCAL_STEPS:
        shape, svg, check, codes, margin, stats = best
        hot = _hot_spots(check, max(LOCAL_RADIUS_MM, 3 * rules["bridges"]["threshold_mm"]))
        shape = simplify_locally(shape, hot, spec, rules, LOCAL_MARGINS[min(local, len(LOCAL_MARGINS) - 1)])
        svg = _write(shape, spec)
        local += 1
        try:
            check = check_svg(svg, spec, workshop)
        except InputError as error:
            report["rounds"].append({"local_simplification": local, "error": str(error)})
            continue
        codes = _codes(check)
        report["rounds"].append({"local_simplification": local, "remaining_codes": codes})
        if len(codes) < len(best[3]):
            best = (shape, svg, check, codes, margin, stats)
    shape, svg, check, codes, margin, stats = best
    refined = _targeted_refinement(shape, check, panel, rules, spec, workshop) or _regular_openings(
        shape, check, spec, workshop
    )
    if refined is not None:
        shape, svg, check, refined_area = refined
        codes = _codes(check)
        report["targeted_repair_percent_of_panel"] = refined_area
    difference = shape.symmetric_difference(baseline).area
    report.update(
        accepted=not codes,
        remaining_codes=codes,
        margin=margin,
        local_simplifications=local,
        **stats,
        changed_area_percent=round(100 * difference / max(baseline.area, 1e-9), 2),
        max_deviation_mm=round(float(shape.boundary.hausdorff_distance(baseline.boundary)), 2),
        metal_area_mm2=round(shape.area, 1),
    )
    return shape, svg, check, report


def conform_trace(raw, spec, scale, workshop=None, *, preserve_details=False):
    """Check photo resolution before allowing either repair strategy to change the drawing."""
    repair = local_attachments if preserve_details else conform_geometry
    from .cutting_workflow import check_svg
    original = _write(raw, spec)
    initial = check_svg(original, spec, workshop, source_mm_per_pixel=scale)
    if any("source_mm_per_pixel" in f["evidence"] for f in initial["findings"]):
        return _unchanged(raw, original, initial, dict(
            before_codes=_codes(initial), rounds=[], photo_review_required=True))
    return repair(raw, spec, workshop)


def conform_png(source, spec, workshop=None, *, threshold=None, black_is_metal=True, preserve_details=False):
    """PNG → SVG en mm conforme au brief. Le rapport dit ce qui a été changé et ce qui reste."""
    with tempfile.TemporaryDirectory(prefix="acier-conform-png-") as directory:
        mask = Path(directory) / "mask.png"
        px_width, px_height, level, share = binarize(source, mask, threshold, black_is_metal)
        traced, px_width, px_height, vectorization = vectorize_mask(mask, directory)
    raw, placement = fit(traced, px_width, px_height, spec)
    shape, svg, check, report = conform_trace(raw, spec, max(placement["scale_mm_per_px"]), workshop,
                                              preserve_details=preserve_details)
    report.update(
        source=str(source),
        threshold=level,
        metal_share=round(share, 3),
        placement=placement,
        vectorization=vectorization,
    )
    return {"svg": svg, "check": check, "report": report, "geometry": shape, "raw": raw}


def default_spec():
    return dict(
        width_mm=400,
        height_mm=400,
        thickness_mm=3,
        bridge_mm=8,
        hole_mm=3,
        border_mm=20,
        tolerance_mm=0.15,
        process="laser",
        supplier="Oxymax (Bretagne)",
        material="S355J2WP",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("image", type=Path)
    parser.add_argument("svg", type=Path)
    for key, value in (
        ("width-mm", 400),
        ("height-mm", 400),
        ("thickness-mm", 3),
        ("bridge-mm", 8),
        ("hole-mm", 3),
        ("border-mm", 20),
    ):
        parser.add_argument("--" + key, type=float, default=value)
    parser.add_argument("--threshold", type=int)
    parser.add_argument("--white-is-metal", action="store_true")
    args = parser.parse_args(argv)
    if args.svg.exists():
        raise SystemExit("Le SVG de sortie existe déjà.")
    spec = {
        **default_spec(),
        **{k: getattr(args, k) for k in ("width_mm", "height_mm", "thickness_mm", "bridge_mm", "hole_mm", "border_mm")},
    }
    try:
        result = conform_png(args.image, spec, threshold=args.threshold, black_is_metal=not args.white_is_metal)
    except InputError as error:
        raise SystemExit(str(error)) from error
    args.svg.write_text(result["svg"])
    print(json.dumps(result["report"], ensure_ascii=False, indent=2))
    return 0 if result["report"]["accepted"] else 2


if __name__ == "__main__":
    sys.exit(main())
