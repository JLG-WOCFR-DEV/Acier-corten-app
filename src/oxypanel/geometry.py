import math
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, GeometryCollection, box, LinearRing
from shapely.ops import unary_union, polygonize, nearest_points
from shapely import affinity
from .model import InputError


def polygons(geometry):
    if isinstance(geometry, Polygon):
        return [] if geometry.is_empty else [geometry]
    if isinstance(geometry, (MultiPolygon, GeometryCollection)):
        return [p for g in geometry.geoms for p in polygons(g)]
    return []


def rings_to_region(rings, rule="evenodd"):
    """Contours simples non tangents. Refus des doublons et croisements."""
    if rule not in ("evenodd", "nonzero"):
        raise InputError(f"Règle de remplissage inconnue : {rule}")
    shells = []
    signs = []
    for coords in rings:
        if len(coords) < 4 or coords[0] != coords[-1]:
            raise InputError("Contour ouvert ou dégénéré.")
        p = Polygon(coords)
        if not p.is_valid or p.area <= 1e-10:
            raise InputError("Contour auto-intersecté ou de surface nulle.")
        for other in shells:
            if p.equals(other):
                raise InputError("Contour dupliqué.")
            if p.boundary.intersects(other.boundary):
                raise InputError("Contours croisés ou tangents ; correction explicite nécessaire.")
        shells.append(p)
        signs.append(1 if LinearRing(coords).is_ccw else -1)
    if not shells:
        return Polygon()
    cells = polygonize(unary_union([p.boundary for p in shells]))
    kept = []
    for cell in cells:
        sample = cell.representative_point()
        inside = [i for i, p in enumerate(shells) if p.contains(sample)]
        selected = len(inside) % 2 if rule == "evenodd" else sum(signs[i] for i in inside)
        if selected:
            kept.append(cell)
    return unary_union(kept) if kept else Polygon()


def split_panels(geometry, settings):
    result = []
    for i in range(settings.panels):
        x = i * (settings.panel_width_mm + settings.gap_mm)
        window = box(x, 0, x + settings.panel_width_mm, settings.panel_height_mm)
        cut = geometry.intersection(window)
        result.append(affinity.translate(cut, xoff=-x))
    return result


def finding(code, severity, message, position=None, **evidence):
    out = dict(code=code, severity=severity, message=message, evidence=evidence)
    if position is not None:
        out["position_mm"] = list(position)
    return out


def analyze(geometry, settings):
    parts = polygons(geometry)
    findings = []
    if not parts:
        findings.append(finding("EMPTY", "error", "Aucun métal dans ce panneau."))
    if not geometry.is_valid:
        findings.append(finding("INVALID", "error", "Géométrie non valide."))
    if len(parts) > 1:
        for p in sorted(parts, key=lambda p: p.area)[:-1]:
            findings.append(finding("DISCONNECTED_METAL", "error",
                "Morceau de métal détaché : il ne fait pas partie d'une pièce continue.",
                p.representative_point().coords[0], area_mm2=p.area))
    # Distances entre contours distincts : vrais espacements géométriques,
    # mais ne prétendent pas couvrir les cols internes d'un même contour.
    cutouts = [Polygon(r) for p in parts for r in p.interiors]
    for p in parts:
        holes = [Polygon(r) for r in p.interiors]
        exterior = p.exterior
        for i, hole in enumerate(holes):
            comparisons = [(exterior, "bord extérieur")] + [(h.boundary, "autre découpe") for h in holes[i+1:]]
            for boundary, label in comparisons:
                d = hole.boundary.distance(boundary)
                if d < settings.ligament_alert_mm:
                    a, b = nearest_points(hole.boundary, boundary)
                    findings.append(finding("CLOSE_CUTS", "warning",
                        f"Découpe proche d'un {label} : seuil de démonstration dépassé.",
                        ((a.x+b.x)/2, (a.y+b.y)/2), measured_gap_mm=d,
                        provisional_threshold_mm=settings.ligament_alert_mm))
            # GEOS rotating-calipers can emit numpy FP warnings on parallel
            # rectangle edges; validate the returned coordinates explicitly.
            with np.errstate(divide="ignore",invalid="ignore"):
                rect = list(hole.minimum_rotated_rectangle.exterior.coords)
            if not all(math.isfinite(v) for xy in rect for v in xy):
                raise InputError("Enveloppe de découpe non calculable.")
            short = min(math.dist(rect[k], rect[k+1]) for k in range(4))
            if short < settings.hole_alert_mm:
                findings.append(finding("SMALL_CUTOUT", "warning", "Ouverture étroite à vérifier avec l'atelier.",
                    hole.representative_point().coords[0], enclosing_width_mm=short,
                    provisional_threshold_mm=settings.hole_alert_mm))
    # Érosion = indicateur de fragilité topologique, pas une mesure FEM,
    # ni un certificat de largeur minimale de tous les ligaments.
    erosion = geometry.buffer(-settings.ligament_alert_mm/2)
    eroded_parts = polygons(erosion)
    if parts and len(eroded_parts) > len(parts):
        findings.append(finding("EROSION_DISCONNECTION", "warning",
            "L'érosion du métal sépare la pièce : pont étroit possible. Analyse heuristique.",
            radius_mm=settings.ligament_alert_mm/2, components_after=len(eroded_parts)))
    if parts and erosion.is_empty:
        findings.append(finding("EROSION_COLLAPSE", "warning", "Toute la pièce disparaît sous l'érosion de contrôle.",
            radius_mm=settings.ligament_alert_mm/2))
    area = geometry.area
    gross = settings.panel_width_mm * settings.panel_height_mm
    center = list(geometry.centroid.coords[0]) if area else None
    return {
        "geometry_status": "rejected" if any(f["severity"] == "error" for f in findings)
            else "review_required" if findings else "checked_in_supported_scope",
        "manufacturing_status": "not_evaluated_supplier_profile_unconfirmed",
        "mechanical_status": "not_evaluated",
        "metrics": {"metal_area_mm2": area, "open_area_percent": 100*(1-area/gross),
            "mass_kg": area * settings.thickness_mm * settings.density_kg_m3 * 1e-9,
            "centroid_mm": center, "cut_length_mm": geometry.boundary.length,
            "metal_components": len(parts), "holes": len(cutouts),
            "closed_cut_contours": len(parts)+len(cutouts)},
        "findings": findings,
        "limitations": ["Seuils de démonstration non approuvés par Oxymax.",
            "Les distances entre contours et l'érosion ne détectent pas toutes les faiblesses mécaniques.",
            "Masse hors cadre, retours, poteaux et fixations.",
            "Nombre de contours distinct du nombre réel d'amorçages choisi par la FAO."]}
