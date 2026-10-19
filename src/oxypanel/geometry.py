import math
import numpy as np
import shapely
from shapely import STRtree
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
    refused = None
    for coords in rings:
        if len(coords) < 4 or coords[0] != coords[-1]:
            refused = InputError("Contour ouvert ou dégénéré.")
            break
        p = Polygon(coords)
        if not p.is_valid or p.area <= 1e-10:
            refused = InputError("Contour auto-intersecté ou de surface nulle.")
            break
        shells.append(p)
        signs.append(1 if LinearRing(coords).is_ccw else -1)
    # Same first refusal as a pairwise scan in input order, without comparing
    # every pair: only boundaries that actually meet are examined.
    boundaries = [p.boundary for p in shells]
    contacts = STRtree(boundaries).query(boundaries, predicate="intersects") if shells else np.empty((2, 0))
    pairs = sorted((int(i), int(j)) for i, j in contacts.T if j < i)
    if pairs:
        i, j = pairs[0]
        if shells[i].equals(shells[j]):
            raise InputError("Contour dupliqué.")
        raise InputError("Contours croisés ou tangents ; correction explicite nécessaire.")
    if refused:
        raise refused
    if not shells:
        return Polygon()
    cells = list(polygonize(unary_union(boundaries)))
    samples = [cell.representative_point() for cell in cells]
    within = STRtree(shells).query(samples, predicate="within")
    inside = [[] for _ in cells]
    for cell, shell in within.T:
        inside[cell].append(int(shell))
    kept = []
    for cell, members in zip(cells, inside):
        selected = len(members) % 2 if rule == "evenodd" else sum(signs[i] for i in members)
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


# Ordres de grandeur usuels (bilan du 17/10/2026, §C3), à faire confirmer par
# Oxymax. Un procédé inconnu reçoit le plancher laser, jamais une valeur plus
# tolérante que l'absolu déclaré.
THICKNESS_FACTORS = {
    "laser": {"bridges": 1.0, "holes": 1.0, "borders": 1.0},
    "plasma": {"bridges": 2.0, "holes": 1.5, "borders": 2.0},
}
SOURCE_PHRASES = {"workshop_profile": "du profil atelier", "cutting_brief": "du brief",
                  "default": "de démonstration", "thickness_factor": "du facteur d'épaisseur provisoire"}


def _rule(key, settings_value, brief_value, workshop, thickness, process):
    measured = (workshop or {}).get("rules", {}).get(key, {}).get("measurement")
    if measured is not None:
        absolute, source = float(measured["value"]), "workshop_profile"
        status = workshop["rules"][key]["status"]
    elif brief_value is not None and brief_value == settings_value:
        absolute, source, status = float(settings_value), "cutting_brief", "provisional"
    else:
        absolute, source, status = float(settings_value), "default", "provisional"
    factor = THICKNESS_FACTORS.get(process, THICKNESS_FACTORS["laser"])[key]
    term = factor * thickness
    governed = "thickness" if term > absolute else "absolute"
    return {"threshold_mm": max(absolute, term), "source": source if governed == "absolute" else "thickness_factor",
            "status": status if governed == "absolute" else "provisional", "governing_term": governed,
            "absolute_mm": absolute, "absolute_source": source, "absolute_status": status, "thickness_factor": factor,
            "thickness_term_mm": term}


def analysis_rules(settings, workshop=None, brief=None, material=None):
    """Seuils d'analyse : mesures du profil atelier, sinon brief, sinon réglages.

    `workshop` est un profil validé (`workshop_profile.describe()["profile"]`),
    `brief` la spécification du brief de découpe. Chaque seuil vaut
    max(valeur absolue, k × épaisseur) selon le procédé. `material` (Material du
    projet) accompagne les seuils jusqu'aux indicateurs de tenue, qui la citent.
    """
    process = brief["process"] if brief else "to_confirm"
    t = settings.thickness_mm
    bridges = _rule("bridges", settings.ligament_alert_mm, brief and brief["bridge_mm"], workshop, t, process)
    holes = _rule("holes", settings.hole_alert_mm, brief and brief["hole_mm"], workshop, t, process)
    # Sans mesure atelier, la distance au bord reprend le pont : la bordure
    # continue du brief reste contrôlée à part (BORDER_INTERRUPTED).
    borders = _rule("borders", settings.ligament_alert_mm, brief and brief["bridge_mm"], workshop, t, process)
    thicknesses = None
    measured = (workshop or {}).get("rules", {}).get("thicknesses", {}).get("measurement")
    if measured is not None:
        thicknesses = {"minimum_mm": float(measured["minimum"]), "maximum_mm": float(measured["maximum"]),
                       "source": "workshop_profile", "status": workshop["rules"]["thicknesses"]["status"]}
    return {"process": process, "thickness_mm": t, "bridges": bridges, "holes": holes, "borders": borders,
            "thicknesses": thicknesses, "material": material.to_dict() if material is not None else None}


def _cites(rule):
    return {"threshold_mm": rule["threshold_mm"], "rule_source": rule["source"], "rule_status": rule["status"]}


def _length(polygon):
    """Plus grand côté du rectangle englobant minimal : longueur d'une zone mince."""
    # GEOS rotating-calipers can emit numpy FP warnings on parallel
    # rectangle edges; validate the returned coordinates explicitly.
    with np.errstate(divide="ignore", invalid="ignore"):
        envelope = polygon.minimum_rotated_rectangle
    if not isinstance(envelope, Polygon):
        return envelope.length
    rect = list(envelope.exterior.coords)
    if not all(math.isfinite(v) for xy in rect for v in xy):
        raise InputError("Enveloppe de zone mince non calculable.")
    return max(math.dist(rect[k], rect[k+1]) for k in range(min(4, len(rect)-1)))


def _metal_residue(parts, core, radius):
    """Métal absent de l'ouverture morphologique, calculé contour par contour.

    Équivaut à geometry.difference(core.buffer(radius)) sans superposer deux
    polygones à des milliers de trous : chaque trou de l'ouverture n'est
    comparé qu'aux trous du métal qu'il recouvre.
    """
    opened = polygons(core.buffer(radius))
    owners = STRtree(parts).query([o.representative_point() for o in opened], predicate="intersects") if opened else np.empty((2, 0))
    owned, seen = [[] for _ in parts], set()
    for o, p in owners.T:
        if o not in seen:
            seen.add(o)
            owned[p].append(opened[o])
    pieces = []
    for part, mine in zip(parts, owned):
        holes = [Polygon(r) for r in part.interiors]
        tree = STRtree(holes)

        def minus_holes(region, enclosed=False):
            near = tree.query(region, predicate="intersects") if holes else []
            # Autour d'une seule ouverture convexe, le métal n'a que des angles
            # rentrants : l'ouverture ne laisse que des éclats d'arrondi.
            if enclosed and len(near) == 1 and _convex(holes[near[0]]):
                return Polygon()
            return region.difference(unary_union([holes[i] for i in near])) if len(near) else region

        pieces.append(minus_holes(Polygon(part.exterior).difference(unary_union([Polygon(o.exterior) for o in mine]))))
        pieces.extend(minus_holes(Polygon(r), True) for o in mine for r in o.interiors)
    # Morceaux disjoints : chaque composante du reliquat tient dans un seul.
    return pieces


def _thin_zones(pieces, radius, admit=None):
    """Zones plus fines que 2 × radius, par ouverture morphologique.

    Un coin convexe ordinaire laisse un reliquat plus court que 2 × radius ;
    les appelants ne retiennent que les zones allongées (languette, pointe)
    ou celles qui relient deux lobes (col). `admit` écarte une composante
    avant le nettoyage, coûteux sur un grand réseau de ponts.
    """
    eps = radius / 20
    zones = []
    for component in (c for piece in pieces for c in polygons(piece)):
        if admit and not admit(component, eps):
            continue
        # Retire les éclats dus à l'approximation polygonale des arcs.
        zones.extend((zone, _length(zone)) for zone in polygons(component.buffer(-eps).buffer(eps)))
    return zones, eps


def _close_cuts(part, bridge, border):
    """Écarts entre contours d'une même pièce, candidats trouvés par STRtree.

    Une paire de découpes ne compte qu'une fois ; le bord extérieur est à part.
    Renvoie (libellé, règle, écart, milieu de l'écart)."""
    rings = [LinearRing(r) for r in part.interiors]
    if not rings:
        return []
    tree = STRtree(rings)
    near = {}
    for i in tree.query(part.exterior, predicate="dwithin", distance=border["threshold_mm"]):
        near.setdefault(int(i), []).append((part.exterior, "bord extérieur", border))
    pairs = tree.query(rings, predicate="dwithin", distance=bridge["threshold_mm"])
    for i, j in sorted((int(i), int(j)) for i, j in pairs.T if i < j):
        near.setdefault(i, []).append((rings[j], "autre découpe", bridge))
    out = []
    for i in sorted(near):
        for boundary, label, rule in near[i]:
            d = rings[i].distance(boundary)
            if d < rule["threshold_mm"]:
                a, b = nearest_points(rings[i], boundary)
                out.append((label, rule, d, ((a.x+b.x)/2, (a.y+b.y)/2)))
    return out


# Au-delà, les zones les moins serrées d'un même code sont résumées en un constat.
MAX_FINDINGS_PER_CODE = 200
GAP_PHRASES = {"autre découpe": "entre découpes", "bord extérieur": "avec le bord extérieur"}


def _bounds(points):
    xy = np.asarray(points)
    return [float(v) for v in (*xy.min(axis=0), *xy.max(axis=0))]


def _close_cut_findings(gaps):
    """Un constat par zone, pas par paire.

    Les écarts de même nature distants de moins de deux fois le seuil sont fusionnés
    de proche en proche ; le constat porte leur nombre, le plus serré (sa position) et
    leur emprise. Un écart isolé garde son constat d'origine. Au-delà de
    MAX_FINDINGS_PER_CODE zones, les moins serrées sont résumées par CLOSE_CUTS_MORE."""
    zones = []
    for label in GAP_PHRASES:
        members = [k for k, gap in enumerate(gaps) if gap[0] == label]
        if not members:
            continue
        points = shapely.points([gaps[k][3] for k in members])
        near = STRtree(points).query(points, predicate="dwithin", distance=2 * gaps[members[0]][1]["threshold_mm"])
        parent = list(range(len(members)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i, j in near.T:
            parent[root(int(i))] = root(int(j))
        grouped = {}
        for i, k in enumerate(members):
            grouped.setdefault(root(i), []).append(k)
        zones.extend(grouped.values())
    tightest = {id(zone): min(zone, key=lambda k: gaps[k][2]) for zone in zones}
    ranked = sorted(zones, key=lambda zone: gaps[tightest[id(zone)]][2])
    kept, rest = ranked[:MAX_FINDINGS_PER_CODE], ranked[MAX_FINDINGS_PER_CODE:]
    out = []
    for zone in sorted(kept, key=lambda zone: zone[0]):
        label, rule, d, position = gaps[tightest[id(zone)]]
        if len(zone) == 1:
            out.append(finding("CLOSE_CUTS", "warning",
                f"Découpe proche d'un {label} : seuil {SOURCE_PHRASES[rule['source']]} dépassé.",
                position, measured_gap_mm=d, **_cites(rule)))
            continue
        widest = max(gaps[k][2] for k in zone)
        out.append(finding("CLOSE_CUTS", "warning",
            f"{len(zone)} écarts {GAP_PHRASES[label]} sous le seuil {SOURCE_PHRASES[rule['source']]} dans cette zone.",
            position, measured_gap_mm=d, count=len(zone), min_gap_mm=d, max_gap_mm=widest, **_cites(rule)))
        out[-1]["cluster_bounds_mm"] = _bounds([gaps[k][3] for k in zone])
    if rest:
        members = [k for zone in rest for k in zone]
        label, rule, d, _ = gaps[min(members, key=lambda k: gaps[k][2])]
        out.append(finding("CLOSE_CUTS_MORE", "warning",
            f"{len(members)} autres écarts du même type, dans {len(rest)} zones moins serrées.",
            count=len(members), zones=len(rest), min_gap_mm=d, max_gap_mm=max(gaps[k][2] for k in members),
            **_cites(rule)))
        out[-1]["cluster_bounds_mm"] = _bounds([gaps[k][3] for k in members])
    return out


def _convex(polygon):
    return polygon.convex_hull.area - polygon.area <= 1e-9 * polygon.area


def _blunt_convex(polygon, minimum_angle_deg=60):
    """Ouverture convexe sans angle aigu : ni col ni pointe possible."""
    if not _convex(polygon):
        return False
    xy = np.asarray(polygon.exterior.coords)[:-1]
    before, after = np.roll(xy, 1, axis=0) - xy, np.roll(xy, -1, axis=0) - xy
    cosine = (before * after).sum(axis=1) / (np.linalg.norm(before, axis=1) * np.linalg.norm(after, axis=1))
    return bool(np.all(cosine <= math.cos(math.radians(minimum_angle_deg))))


def _cutout_findings(hole, rule):
    """Érosion de l'ouverture de la moitié de l'ouverture minimale."""
    radius = rule["threshold_mm"] / 2
    core = hole.buffer(-radius)
    lobes = polygons(core)
    if not lobes:
        inscribed = shapely.maximum_inscribed_circle(hole, radius / 50).length * 2
        return [finding("SMALL_CUTOUT", "warning", "Ouverture étroite à vérifier avec l'atelier.",
            hole.representative_point().coords[0], inscribed_width_mm=inscribed, **_cites(rule))]
    if len(lobes) == 1 and _blunt_convex(hole):
        return []
    necks, tips = [], []
    zones, eps = _thin_zones([hole.difference(core.buffer(radius))], radius)
    for zone, length in zones:
        if len(lobes) > 1 and sum(zone.distance(lobe) <= 1.1 * radius + eps for lobe in lobes) >= 2:
            necks.append(zone.representative_point().coords[0])
        elif length >= 3 * radius:
            # Plus strict que pour le métal (angle < 29° environ au lieu de 39°) :
            # une pointe d'ouverture s'émousse sous le trait sans fragiliser la pièce.
            tips.append(finding("CUTOUT_TIP", "warning",
                "Pointe d'ouverture plus fine que l'ouverture minimale : découpe incomplète possible.",
                zone.representative_point().coords[0], length_mm=length,
                mean_width_mm=zone.area/length, **_cites(rule)))
    if len(lobes) > 1 and not necks:
        # Col trop court pour laisser un reliquat : on le situe entre les deux plus grands lobes.
        a, b = nearest_points(*sorted(lobes, key=lambda lobe: -lobe.area)[:2])
        necks.append(((a.x+b.x)/2, (a.y+b.y)/2))
    return [finding("CUTOUT_NECK", "warning", "Ouverture resserrée par un col plus étroit que l'ouverture minimale.",
                    position, components_after=len(lobes), **_cites(rule)) for position in necks] + tips


def _thin_metal(parts, core, rule):
    """Languettes, porte-à-faux et pointes : métal plus fin que le pont minimal.

    Une zone mince bordée par deux contours distincts est un pont entre
    découpes, déjà signalé par CLOSE_CUTS.
    """
    rings = [LinearRing(r) for p in parts for r in [p.exterior, *p.interiors]]
    tree = STRtree(rings)

    def single_contour(zone, eps):
        shapely.prepare(zone)
        x0, y0, x1, y1 = zone.bounds
        touching = 0
        for i in tree.query(box(x0 - 2*eps, y0 - 2*eps, x1 + 2*eps, y1 + 2*eps)):
            touching += shapely.dwithin(zone, rings[i], 2 * eps)
            if touching >= 2:
                return False
        return True

    radius = rule["threshold_mm"] / 2
    zones, eps = _thin_zones(_metal_residue(parts, core, radius), radius, single_contour)
    out = []
    for zone, length in zones:
        if length < 2 * radius or not single_contour(zone, eps):
            continue
        width = zone.area / length
        out.append(finding("THIN_METAL", "warning",
            "Zone de métal plus fine que le pont minimal (languette, pointe ou porte-à-faux) : risque de pliage.",
            zone.representative_point().coords[0], length_mm=length, mean_width_mm=width,
            slenderness=length / width if width else None, **_cites(rule)))
    return out


def analyze(geometry, settings, rules=None, material=None):
    """Constats et métriques d'un panneau. La matière vient de `material`, sinon des seuils
    (`rules["material"]`), sinon des défauts provisoires des indicateurs de tenue."""
    rules = rules or analysis_rules(settings)
    if material is None:
        material = rules.get("material")
    bridge, cutout, border = rules["bridges"], rules["holes"], rules["borders"]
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
    thickness = rules["thicknesses"]
    if thickness and not thickness["minimum_mm"] <= settings.thickness_mm <= thickness["maximum_mm"]:
        findings.append(finding("THICKNESS_OUTSIDE_PROFILE", "warning",
            "Épaisseur du projet hors de la plage d'épaisseurs du profil atelier.",
            thickness_mm=settings.thickness_mm, minimum_mm=thickness["minimum_mm"],
            maximum_mm=thickness["maximum_mm"], rule_source=thickness["source"], rule_status=thickness["status"]))
    # Distances entre contours distincts : vrais espacements géométriques ;
    # les cols internes d'un même contour relèvent de l'érosion ci-dessous.
    cutouts = [Polygon(r) for p in parts for r in p.interiors]
    findings.extend(_close_cut_findings([gap for p in parts for gap in _close_cuts(p, bridge, border)]))
    for p in parts:
        for hole in (Polygon(r) for r in p.interiors):
            findings.extend(_cutout_findings(hole, cutout))
    # Érosion = indicateur de fragilité, pas une mesure FEM,
    # ni un certificat de largeur minimale de tous les ligaments.
    radius = bridge["threshold_mm"]/2
    erosion = geometry.buffer(-radius)
    eroded_parts = polygons(erosion)
    if parts and len(eroded_parts) > len(parts):
        findings.append(finding("EROSION_DISCONNECTION", "warning",
            "L'érosion du métal sépare la pièce : pont étroit possible. Analyse heuristique.",
            radius_mm=radius, components_after=len(eroded_parts), **_cites(bridge)))
    if parts and erosion.is_empty:
        findings.append(finding("EROSION_COLLAPSE", "warning", "Toute la pièce disparaît sous l'érosion de contrôle.",
            radius_mm=radius, **_cites(bridge)))
    if parts:
        findings.extend(_thin_metal(parts, erosion, bridge))
    # Planéité et rigidité : indicateurs rapides, voir flatness.py.
    from .flatness import flatness
    flat, flat_findings = (flatness(geometry, settings, thin_metal_mm=bridge["threshold_mm"], material=material)
                           if parts else (None, []))
    findings.extend(flat_findings)
    # Une seule densité, donc un seul chiffre de masse, pour le rapport et les indicateurs.
    density_kg_m3 = flat["density_kg_m3"] if flat else settings.density_kg_m3
    area = geometry.area
    gross = settings.panel_width_mm * settings.panel_height_mm
    center = list(geometry.centroid.coords[0]) if area else None
    sources = {rules[key]["source"] for key in ("bridges", "holes", "borders")}
    keys = ("bridges", "holes", "borders")
    # A confirmed profile stays confirmed when k × thickness governs; only the factor is provisional.
    profile = all(rules[k]["absolute_source"] == "workshop_profile" and rules[k].get("absolute_status", rules[k]["status"]) == "confirmed"
                  for k in keys)
    confirmed = profile and sources == {"workshop_profile"}
    profile_with_factors = profile and not confirmed
    return {
        "geometry_status": "rejected" if any(f["severity"] == "error" for f in findings)
            else "review_required" if findings else "checked_in_supported_scope",
        "manufacturing_status": "not_evaluated_supplier_profile_unconfirmed",
        "mechanical_status": "not_evaluated",
        "metrics": {"metal_area_mm2": area, "open_area_percent": 100*(1-area/gross),
            "mass_kg": area * settings.thickness_mm * density_kg_m3 * 1e-9,
            "centroid_mm": center, "cut_length_mm": geometry.boundary.length,
            "metal_components": len(parts), "holes": len(cutouts),
            "closed_cut_contours": len(parts)+len(cutouts), "flatness": flat},
        "rules": rules,
        "findings": findings,
        "limitations": ["Seuils du profil atelier confirmé, sans accord de fabrication." if confirmed
                else "Seuils du profil atelier confirmé ; facteurs d'épaisseur provisoires, à confirmer par Oxymax."
                if profile_with_factors else "Seuils de démonstration non approuvés par Oxymax.",
            "Les distances entre contours et l'érosion ne détectent pas toutes les faiblesses mécaniques.",
            "Masse hors cadre, retours, poteaux et fixations.",
            "Flèche et contrainte au vent : poutre entre deux appuis, vent de référence 0,6 kN/m², "
            "sans coefficient de sécurité ni effet de plaque ; à confirmer par un calcul pour le site."
            + (f" Limite élastique : {flat['yield_source_text']}." if flat else ""),
            "Nombre de contours distinct du nombre réel d'amorçages choisi par la FAO."]}
