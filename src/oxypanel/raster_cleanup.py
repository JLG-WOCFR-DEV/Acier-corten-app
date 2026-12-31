"""Physical cleanup, after framing and before panel gaps. Always replayed from input."""
import math

from shapely.geometry import Polygon
from shapely.ops import unary_union

from .geometry import polygons
from .image_reading import validate as validate_reading
from .model import InputError

LIMITS = {"dust_area_mm2": 100, "smoothing_mm": 0.15, "simplify_mm": 0.15}
AREA_FRACTION = 0.001


def validate(options):
    if (not isinstance(options, dict) or set(options) - {"threshold", "invert", "reading", *LIMITS}
            or type(options.get("threshold")) is not int or not 1 <= options["threshold"] <= 254
            or type(options.get("invert")) is not bool):
        raise InputError("Réglages image invalides", code="schema")
    validate_reading(options.get("reading", "light"))
    for key, maximum in LIMITS.items():
        value = options.get(key, 0)
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or not 0 <= value <= maximum):
            raise InputError("Réglage de nettoyage hors limites", code="schema")
    return options


def metrics(geometry):
    parts = polygons(geometry)
    return {"area_mm2": geometry.area, "components": len(parts),
            "holes": sum(len(p.interiors) for p in parts),
            "vertices": sum(len(r.coords) - 1 for p in parts for r in [p.exterior, *p.interiors])}


def guard(before, after, tolerance, reference):
    """Local and cumulative checks; dust is the only permitted topological loss."""
    def topology(g):
        return sorted(len(p.interiors) for p in polygons(g))

    if after.is_empty or not after.is_valid or topology(before) != topology(after):
        raise InputError("Le nettoyage supprimerait un trou ou séparerait du métal. Réduisez le réglage.",
                         code="raster_cleanup_topology")
    matched = set()
    for part in polygons(before):
        candidates = [(i, p) for i, p in enumerate(polygons(after)) if p.intersection(part).area > 1e-10]
        if len(candidates) != 1 or candidates[0][0] in matched:
            raise InputError("Le nettoyage fusionnerait ou séparerait du métal. Réduisez le réglage.",
                             code="raster_cleanup_topology")
        index, candidate = candidates[0]
        matched.add(index)
        holes = [Polygon(r) for r in candidate.interiors]
        hole_matches = set()
        for ring in part.interiors:
            hits = [i for i, h in enumerate(holes) if h.intersection(Polygon(ring)).area > 1e-10]
            if len(hits) != 1 or hits[0] in hole_matches:
                raise InputError("Le nettoyage modifierait les petits trous. Réduisez le réglage.",
                                 code="raster_cleanup_topology")
            hole_matches.add(hits[0])
    if any(abs(a - b) > 1e-8 for a, b in zip(after.bounds, reference.bounds)):
        raise InputError("Le nettoyage modifierait les bords. Réduisez le réglage.", code="raster_cleanup_bounds")
    if before.boundary.hausdorff_distance(after.boundary) > tolerance + 1e-8:
        raise InputError("Le nettoyage dépasse l’écart demandé. Réduisez le réglage.", code="raster_cleanup_deviation")
    if after.symmetric_difference(reference).area > reference.area * AREA_FRACTION + 1e-8:
        raise InputError("Le nettoyage change trop le motif. Réduisez le réglage.", code="raster_cleanup_area")


def clean(geometry, options, settings):
    validate(options)
    amounts = {key: options.get(key, 0) for key in LIMITS}
    if max(amounts["smoothing_mm"], amounts["simplify_mm"]) > settings.tolerance_mm:
        raise InputError("Le nettoyage dépasse la tolérance du dessin. Réduisez le réglage.",
                         code="raster_cleanup_deviation")
    before = metrics(geometry)
    kept = [p for p in polygons(geometry) if p.area >= amounts["dust_area_mm2"]]
    result = (unary_union(kept) if kept else Polygon()) if amounts['dust_area_mm2'] else geometry
    reference = result
    after_dust = metrics(result)
    stages = [{"operation": "remove_metal_islands", "before": before, "after": after_dust,
               "removed_area_mm2": max(0, before["area_mm2"] - after_dust["area_mm2"])}]
    for key, operation in (("smoothing_mm", "smooth"), ("simplify_mm", "simplify")):
        previous = result
        amount = amounts[key]
        if amount and not result.is_empty:
            if operation == "smooth":
                changed = result.buffer(amount).buffer(-amount).buffer(-amount).buffer(amount)
                # Keep the exterior extent and stock-edge details exactly as supplied.
                protected = result.envelope.boundary.buffer(2 * amount)
                changed = changed.difference(protected).union(result.intersection(protected))
            else:
                changed = result.simplify(amount, preserve_topology=True)
            guard(result, changed, amount, reference)
            result = changed
        stages.append({"operation": operation, "before": metrics(previous), "after": metrics(result),
                       "boundary_deviation_mm": (previous.boundary.hausdorff_distance(result.boundary)
                                                 if result is not previous else 0),
                       "difference_area_mm2": previous.symmetric_difference(result).area})
    total_deviation = reference.boundary.hausdorff_distance(result.boundary) if result is not reference else 0
    if total_deviation > settings.tolerance_mm + 1e-8:
        raise InputError("Le nettoyage dépasse la tolérance du dessin. Réduisez le réglage.",
                         code="raster_cleanup_deviation")
    return result, {"schema_version": 1, "kind": "RasterCleanup", "options": amounts,
                    "units": "mm", "position": "after_framing_before_panel_gaps", "recovery": "input",
                    "limits": {**LIMITS, "area_fraction": AREA_FRACTION,
                               "boundary_deviation_mm": settings.tolerance_mm},
                    "before": before, "after": metrics(result), "stages": stages,
                    "boundary_deviation_mm": total_deviation,
                    "difference_area_mm2_after_dust": reference.symmetric_difference(result).area}
