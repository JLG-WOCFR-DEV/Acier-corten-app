"""Pure reinforcement step validation, geometry transforms, and change/aggravation checks.

Extracted from ``reinforcement_search.py`` (Roadmap L2 / R3) with zero behaviour change.
"""

import math
from collections import Counter

from shapely.geometry import LineString, Point, box

from .conformance import _clean
from .geometry import polygons
from .mechanical_case import number
from .model import InputError

STEP_KINDS = ("bridge", "fillet", "thicken", "offset", "fill")
MAX_STEPS = 16
MAX_FILL_FRACTION = 0.005
IGNORED_FINDINGS = {"BRIEF_SETTINGS_CHANGED"}
REMOVED_TOLERANCE_MM2 = 0.01


def _closing(geometry, radius):
    return geometry.buffer(radius, quad_segs=8).buffer(-radius, quad_segs=8)


def _position(value, settings):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise InputError("Position X,Y requise")
    return [number(value[0], "X", 0, settings.panel_width_mm), number(value[1], "Y", 0, settings.panel_height_mm)]


def validate_steps(steps, settings):
    """Strictly normalise serialisable steps. Raises InputError on any unknown field."""
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise InputError(f"Un ensemble de renforts contient de 1 à {MAX_STEPS} étapes.")
    side = min(settings.panel_width_mm, settings.panel_height_mm)
    diagonal = math.hypot(settings.panel_width_mm, settings.panel_height_mm) / 2
    normalised = []
    for step in steps:
        if not isinstance(step, dict):
            raise InputError("Étape de renfort invalide.")
        kind = step.get("kind")
        if kind == "bridge":
            if set(step) != {"kind", "points", "width_mm", "fillet_radius_mm"}:
                raise InputError("Pont de renfort : champs inconnus ou manquants.")
            points = step["points"]
            if not isinstance(points, list) or not 2 <= len(points) <= 8:
                raise InputError("Pont de renfort : 2 à 8 points requis.")
            points = [_position(p, settings) for p in points]
            if LineString(points).length <= 0:
                raise InputError("Pont de renfort : points confondus.")
            normalised.append(
                {
                    "kind": kind,
                    "points": points,
                    "width_mm": number(step["width_mm"], "largeur de pont", 1.0, side / 4),
                    "fillet_radius_mm": number(step["fillet_radius_mm"], "rayon de congé", 0.0, 25.0),
                }
            )
        elif kind == "fillet":
            if set(step) != {"kind", "center", "radius_mm", "fillet_radius_mm"}:
                raise InputError("Congé de renfort : champs inconnus ou manquants.")
            normalised.append(
                {
                    "kind": kind,
                    "center": _position(step["center"], settings),
                    # Up to the whole panel: a global fillet rounds every re-entrant corner.
                    "radius_mm": number(step["radius_mm"], "rayon de zone", 1.0, diagonal),
                    "fillet_radius_mm": number(step["fillet_radius_mm"], "rayon de congé", 0.5, 25.0),
                }
            )
        elif kind == "thicken":
            if set(step) != {"kind", "center", "radius_mm", "amount_mm"}:
                raise InputError("Épaississement de renfort : champs inconnus ou manquants.")
            radius = number(step["radius_mm"], "rayon de zone", 1.0, side / 4)
            normalised.append(
                {
                    "kind": kind,
                    "center": _position(step["center"], settings),
                    "radius_mm": radius,
                    "amount_mm": number(step["amount_mm"], "épaississement", 0.1, min(radius / 2, 10.0)),
                }
            )
        elif kind == "offset":
            if set(step) != {"kind", "amount_mm"}:
                raise InputError("Décalage du contour : champs inconnus ou manquants.")
            normalised.append({"kind": kind, "amount_mm": number(step["amount_mm"], "décalage du contour", 0.05, 3.0)})
        elif kind == "fill":
            if set(step) != {"kind", "point"}:
                raise InputError("Comblement d’ouverture : champs inconnus ou manquants.")
            normalised.append({"kind": kind, "point": _position(step["point"], settings)})
        else:
            raise InputError("Type d’étape de renfort inconnu.")
    return normalised


def _apply_step(shape, step, bounds, preserved=None):
    kind = step["kind"]
    if kind == "offset":
        # Outward offset of every contour; simplified less than the offset, so it still covers the metal.
        amount = step["amount_mm"]
        return shape.union(shape.buffer(amount, quad_segs=8).simplify(min(0.02, amount / 4)).intersection(bounds))
    if kind == "fill":
        point = Point(step["point"])
        found = [v for v in polygons(bounds.difference(shape)) if v.covers(point)]
        if len(found) != 1:
            raise InputError("Le point de comblement doit être dans une seule ouverture.")
        if preserved is not None and found[0].intersection(preserved).area > 1e-6:
            raise InputError("L’ouverture à combler touche une zone de dessin protégée.")
        if found[0].area > MAX_FILL_FRACTION * bounds.area:
            raise InputError(f"Comblement limité aux ouvertures de moins de {MAX_FILL_FRACTION * 100:g} % du panneau.")
        return shape.union(found[0])
    if kind == "bridge":
        link = LineString(step["points"]).buffer(step["width_mm"] / 2, quad_segs=8).intersection(bounds)
        if preserved is not None and link.difference(shape).intersection(preserved).area > 1e-6:
            # A bridge cut in two by a protected zone would link nothing.
            raise InputError("Le pont traverse une zone de dessin protégée.")
        joined = shape.union(link)
        fillet = step["fillet_radius_mm"]
        if fillet > 0:
            # The closing inside link+2f only depends on metal within link+4f.
            window = link.buffer(4 * fillet, quad_segs=8)
            rounded = _closing(joined.intersection(window), fillet).intersection(link.buffer(2 * fillet, quad_segs=8))
            joined = joined.union(rounded.simplify(0.05))
        return joined
    disk = Point(step["center"]).buffer(step["radius_mm"], quad_segs=16)
    if kind == "fillet":
        fillet = step["fillet_radius_mm"]
        rounded = _closing(shape.intersection(disk.buffer(2 * fillet, quad_segs=8)), fillet).intersection(disk)
        return shape.union(rounded.simplify(0.05))
    amount = step["amount_mm"]
    grown = shape.intersection(disk.buffer(amount, quad_segs=8)).buffer(amount, quad_segs=8).intersection(disk)
    return shape.union(grown.simplify(0.05))


def apply_steps(geometry, steps, settings, preserved=None):
    """Deterministic geometry for validated steps. Near-duplicate vertices are removed
    once at the end: they made meshing time out on the manual 02-ramures variant.

    Metal a step would add inside ``preserved`` is cut away, so an offset or a fillet
    goes around protected zones instead of being refused; an opening that touches one
    is never filled and a bridge never crosses one."""
    bounds = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
    shape = geometry
    for step in steps:
        changed = _apply_step(shape, step, bounds, preserved)
        if preserved is not None:
            changed = shape.union(changed.difference(preserved))
        shape = _clean(changed)
    return _clean(shape.intersection(bounds)).simplify(1e-6)


def _voids(geometry, settings):
    return polygons(box(0, 0, settings.panel_width_mm, settings.panel_height_mm).difference(geometry))


def _min_void_area(settings):
    return max(settings.ligament_alert_mm**2, 25.0)


def _void_counts(geometry, settings):
    smallest = _min_void_area(settings)
    voids = _voids(geometry, settings)
    small_count = sum(1 for v in voids if v.area < smallest or v.buffer(-settings.hole_alert_mm / 2).is_empty)
    return small_count, len(voids) - small_count


def check_change(original, changed, settings, preserved=None, *, allowed_fills=0, _before_counts=None):
    """Return a refusal reason, or None when the reinforcement is acceptable."""
    if changed.is_empty or not changed.is_valid:
        return "Géométrie renforcée invalide."
    if original.difference(changed).area > REMOVED_TOLERANCE_MM2:
        return "Le renfort retirerait du métal existant."
    added = changed.difference(original)
    if added.area <= 1.0:
        return "Le renfort n’ajoute presque aucun métal."
    if preserved is not None and added.intersection(preserved).area > 1e-6:
        return "Le renfort modifierait une zone de dessin protégée."
    before_small, before_large = _before_counts if _before_counts is not None else _void_counts(original, settings)
    after_small, after_large = _void_counts(changed, settings)
    lost = before_large - after_large
    if after_small > before_small:
        return "Le renfort laisserait un évidement trop petit pour la découpe."
    if lost > allowed_fills:
        return "Le renfort comblerait un évidement du dessin."
    return None


def _density(analysis):
    return ((analysis.get("metrics") or {}).get("flatness") or {}).get("max_local_cut_density_m_per_m2")


def aggravation(before, after):
    """Refusal reason when the cutting analysis gets worse: a new finding, or a denser cut
    where the original already exceeds the cut-density threshold."""
    base = Counter(f["code"] for f in before["findings"])
    codes = Counter(f["code"] for f in after["findings"])
    worse = sorted(code for code, count in codes.items() if count > base[code])
    if worse:
        return "Nouveaux constats de découpe : " + ", ".join(worse)
    old, new = _density(before), _density(after)
    if codes["CUT_DENSITY"] and old is not None and new is not None and new > old + 0.01:
        return f"Densité de découpe aggravée : {old:.2f} → {new:.2f} m/m²."
    return None


def describe(step):
    if step["kind"] == "bridge":
        (x1, y1), (x2, y2) = step["points"][0], step["points"][-1]
        return f"Pont {step['width_mm']:g} mm ({x1:.0f}, {y1:.0f}) → ({x2:.0f}, {y2:.0f})"
    if step["kind"] == "offset":
        return f"Décalage du contour de {step['amount_mm']:g} mm"
    if step["kind"] == "fill":
        x, y = step["point"]
        return f"Comblement de l’ouverture en ({x:.0f}, {y:.0f})"
    x, y = step["center"]
    if step["kind"] == "fillet":
        return f"Congés R {step['fillet_radius_mm']:g} mm autour de ({x:.0f}, {y:.0f})"
    return f"Épaississement {step['amount_mm']:g} mm autour de ({x:.0f}, {y:.0f})"
