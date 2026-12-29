"""Bounded contour simplification for the mechanical mesh only.

Traced drawings carry vertices far closer than any cutting tolerance, down to 1e-7 mm.
Gmsh must keep each of them, which gives flat triangles or meshes too large to solve.
The drawing, the DXF, the masses reported by the analysis and the physical identity
always keep the exact contours.
"""

import hashlib

import numpy as np
import shapely
from shapely.geometry import Polygon

from .model import InputError

POLICIES = ("exact", "simplified_v1")
# simplified_v1 contract: changing any of these values requires a new policy name.
TOLERANCE_MM = 0.05
MAX_RELATIVE_AREA_CHANGE = 1e-3


def _vertices(geometry):
    return sum(len(ring.coords) - 1 for ring in (geometry.exterior, *geometry.interiors))


def _refusal(geometry, simplified):
    """Why the simplified contours cannot stand for the exact ones, or None."""
    if not isinstance(simplified, Polygon) or simplified.is_empty or not simplified.is_valid:
        return "contours simplifiés non valides"
    if len(simplified.interiors) != len(geometry.interiors):
        return "nombre d’évidements modifié"
    if simplified.bounds != geometry.bounds:
        return "dimensions extérieures modifiées"
    if abs(simplified.area - geometry.area) > MAX_RELATIVE_AREA_CHANGE * geometry.area:
        return "surface de métal modifiée"
    # The support model holds straight outer edges: their corners must survive.
    corners = shapely.box(*geometry.bounds).exterior.coords[:-1]
    before, after = set(geometry.exterior.coords), set(simplified.exterior.coords)
    if any(corner in before and corner not in after for corner in corners):
        return "coin du panneau supprimé"
    return None


def _deviation(geometry, simplified):
    # Kept vertices are original ones, so removed vertices carry the whole deviation.
    boundary = simplified.boundary
    shapely.prepare(boundary)
    return float(np.max(shapely.distance(shapely.points(shapely.get_coordinates(geometry)), boundary)))


def simplify_contours(geometry, policy="exact"):
    """Contours to mesh and their record. A refused simplification keeps the exact contours and says why."""
    if policy not in POLICIES:
        raise InputError("Détail des contours inconnu")
    if policy == "exact":
        return geometry, {"policy": policy, "applied": False}
    record = {"policy": policy, "tolerance_mm": TOLERANCE_MM, "vertices_before": _vertices(geometry)}
    # GEOS may exceed the tolerance it is given (0.084 mm measured for 0.05), depending only on
    # where each contour starts. A second pass at half of it then stays within the same bound.
    for setting in (TOLERANCE_MM, TOLERANCE_MM / 2):
        simplified = shapely.simplify(geometry, setting, preserve_topology=True)
        reason = _refusal(geometry, simplified)
        if reason is not None:
            break
        deviation = _deviation(geometry, simplified)
        if deviation <= TOLERANCE_MM * (1 + 1e-9):
            break
        reason = "écart supérieur à la tolérance"
    if reason is not None:
        return geometry, {**record, "applied": False, "reason": reason}
    return simplified, {
        **record,
        "applied": True,
        "simplify_setting_mm": setting,
        "vertices_after": _vertices(simplified),
        "max_deviation_mm": deviation,
        "exact_area_mm2": geometry.area,
        "relative_area_change": (simplified.area - geometry.area) / geometry.area,
        "exact_wkb_sha256": hashlib.sha256(geometry.wkb).hexdigest(),
        "meshed_wkb_sha256": hashlib.sha256(simplified.wkb).hexdigest(),
    }
