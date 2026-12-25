from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
import copy
from dataclasses import asdict
import hashlib
import json
import math
import os
import threading

import numpy as np
import shapely
from shapely import STRtree
from shapely.geometry import Polygon, MultiPolygon, GeometryCollection, box, LinearRing, LineString
from shapely.ops import unary_union, polygonize, nearest_points
from shapely import affinity
from .model import InputError


def polygons(geometry):
    if isinstance(geometry, Polygon):
        return [] if geometry.is_empty else [geometry]
    if isinstance(geometry, MultiPolygon):
        if geometry.is_empty:
            return []
        parts = shapely.get_parts(geometry)
        return parts[~shapely.is_empty(parts)].tolist()
    if isinstance(geometry, GeometryCollection):
        if geometry.is_empty:
            return []
        parts = shapely.get_parts(geometry)
        out = []
        for p in parts:
            t = p.geom_type
            if t == "Polygon":
                if not p.is_empty:
                    out.append(p)
            elif t in ("MultiPolygon", "GeometryCollection"):
                out.extend(polygons(p))
        return out
    return []


def _groups(pairs, count):
    """Connected groups of `count` items linked by `pairs` (i, j), each listed in index order, by first member."""
    parent = list(range(count))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, j in pairs:
        parent[root(int(i))] = root(int(j))
    grouped = {}
    for i in range(count):
        grouped.setdefault(root(i), []).append(i)
    return list(grouped.values())


# GEOS releases the GIL: independent buffers run side by side in threads.
WORKERS = min(8, os.cpu_count() or 1)


def _buffers(geometries, distance):
    """Geometry.buffer(distance) of each geometry (16 segments per quarter circle, not shapely.buffer's 8), in threads."""
    geometries = np.asarray(geometries, dtype=object)
    if len(geometries) < 2:
        return shapely.buffer(geometries, distance, quad_segs=16)
    chunks = np.array_split(geometries, min(len(geometries), 4 * WORKERS))
    with ThreadPoolExecutor(WORKERS) as pool:
        return np.concatenate(list(pool.map(lambda chunk: shapely.buffer(chunk, distance, quad_segs=16), chunks)))


def dilate(geometry, radius):
    """Polygons of geometry.buffer(radius), the same vertex for vertex, without one buffer of the whole.

    Components further apart than 2 × radius stay apart once dilated: each group of
    components that may meet is buffered on its own, and the results are already
    disjoint, so nothing is merged. Only their order differs from GEOS's."""
    parts = np.array(polygons(geometry), dtype=object)
    if not len(parts):
        return []
    reach = 2 * radius * 1.01
    x0, y0, x1, y1 = shapely.bounds(parts).T
    i, j = STRtree(parts).query(shapely.box(x0 - reach, y0 - reach, x1 + reach, y1 + reach))
    i, j = i[i < j], j[i < j]
    # The larger of each pair is prepared, so a frame with thousands of vertices is indexed once.
    sizes = shapely.get_num_coordinates(parts)
    larger = sizes[i] >= sizes[j]
    shapely.prepare(parts)
    near = shapely.dwithin(parts[np.where(larger, i, j)], parts[np.where(larger, j, i)], reach)
    groups = [parts[g[0]] if len(g) == 1 else MultiPolygon(list(parts[g]))
              for g in _groups(zip(i[near], j[near]), len(parts))]
    dilated = _buffers(groups, radius)
    if _reduced_precision(dilated):
        # GEOS retried a group on a coarser grid; the whole buffer would have been retried on its own grid.
        return polygons(geometry.buffer(radius))
    return [p for g in dilated for p in polygons(g)]


def _reduced_precision(geometries):
    """True when one result has every coordinate on a 10⁻ᵏ mm grid: GEOS's fallback after a robustness failure."""
    xy, owner = shapely.get_coordinates(geometries, return_index=True)
    for k in range(12, -1, -1):
        scale = 10.0 ** k
        off = np.floor(xy * scale + 0.5) / scale != xy
        if np.any(np.bincount(owner, off.any(axis=1), len(geometries)) == 0):
            return True
    return False


class Openings:
    """Erosions and morphological openings of one geometry, each radius computed once.

    `prefetch` starts a radius in a background thread: GEOS releases the GIL, so a
    long erosion runs while the rest of the analysis goes on."""

    def __init__(self, geometry):
        self.geometry = geometry
        shapely.prepare(geometry)
        self._lock = threading.Lock()
        self._results = {}
        self._hole_trees = None

    def hole_indexes(self, parts):
        """Per-part (holes, STRtree(holes)) computed once and reused by _thin_metal and _long_bridges."""
        if self._hole_trees is None:
            indexed = []
            for part in parts:
                holes = [Polygon(r) for r in part.interiors]
                indexed.append((holes, STRtree(holes) if holes else None))
            self._hole_trees = indexed
        return self._hole_trees

    def _once(self, key, compute):
        with self._lock:
            future, owner = self._results.get(key), False
            if future is None:
                future = self._results[key] = Future()
                owner = True
        if owner:
            try:
                future.set_result(compute())
            except BaseException as error:
                future.set_exception(error)
        return future.result()

    def core(self, radius):
        """geometry.buffer(-radius)."""
        return self._once(("core", radius), lambda: self.geometry.buffer(-radius))

    def opened(self, radius):
        """Polygons of geometry.buffer(-radius).buffer(radius), see dilate."""
        return self._once(("opened", radius), lambda: dilate(self.core(radius), radius))

    def prefetch(self, radius):
        threading.Thread(target=self.opened, args=(radius,), daemon=True).start()


def _steady(parts, openings, radius):
    """The same metal, at 10⁻⁵ mm when GEOS cannot erode it at full precision.

    An outline written with nine decimals, as every applied correction is, can defeat the noding of GEOS: it answers
    on its own grid, and the opening leaves films of a few hundredths of a millimetre along sound edges. Each film
    long enough was reported as a tongue too thin to cut, and hid the real ones it touched."""
    if not _reduced_precision([openings.core(radius)]):
        return parts, openings
    rounded = shapely.transform(openings.geometry, lambda xy: np.round(xy, 5))
    again = polygons(rounded)
    if not rounded.is_valid or len(again) != len(parts):
        return parts, openings
    steady = Openings(rounded)
    return (parts, openings) if _reduced_precision([steady.core(radius)]) else (again, steady)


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


def surfaces(geometry):
    """A clip flush with a cutout also returns the shared edge: keep the metal, drop lines and points."""
    return geometry if isinstance(geometry, (Polygon, MultiPolygon)) else MultiPolygon(polygons(geometry))


def split_panels(geometry, settings):
    result = []
    for i in range(settings.panels):
        x = i * (settings.panel_width_mm + settings.gap_mm)
        window = box(x, 0, x + settings.panel_width_mm, settings.panel_height_mm)
        cut = surfaces(geometry.intersection(window))
        result.append(affinity.translate(cut, xoff=-x))
    return result


def finding(code, severity, message, position=None, **evidence):
    out = dict(code=code, severity=severity, message=message, evidence=evidence)
    if position is not None:
        out["position_mm"] = list(position)
    return out


# Ordres de grandeur usuels (bilan du 17/10/2026, §C3), provisoires tant qu'Oxymax ne
# les a pas confirmés. Le jet d'eau, sans effet thermique, reprend le laser. Un procédé
# inconnu reçoit le facteur le plus strict (plasma), jamais une valeur plus tolérante.
THICKNESS_FACTORS = {
    "laser_fibre": {"bridges": 1.0, "holes": 1.0, "borders": 1.0},
    "plasma": {"bridges": 2.0, "holes": 1.5, "borders": 2.0},
    "jet_eau": {"bridges": 1.0, "holes": 1.0, "borders": 1.0},
}
STRICTEST_PROCESS = "plasma"
# Le brief de découpe nomme le laser sans préciser sa source.
PROCESS_ALIASES = {"laser": "laser_fibre"}
# Formats de tôle courants et marge de bord, provisoires. Oxymax ne publie que ses tables laser
# (oxymax_public.py), pas les formats de tôle en stock : ceux-ci restent à obtenir de l'atelier.
DEFAULT_SHEET_FORMATS = ({"width_mm": 1000.0, "height_mm": 2000.0}, {"width_mm": 1250.0, "height_mm": 2500.0},
                         {"width_mm": 1500.0, "height_mm": 3000.0})
SHEET_MARGIN_MM = 10.0
SOURCE_PHRASES = {"workshop_conflict": "conservateur en attente de résolution du conflit atelier", "workshop_profile": "du profil atelier", "cutting_brief": "du brief",
                  "default": "de démonstration", "thickness_factor": "du facteur d'épaisseur provisoire",
                  "long_bridge_factor": "des ponts longs, provisoire"}
# Un pont long vibre et se voile plus qu'un pont court de même largeur : au-delà de
# LONG_BRIDGE_LENGTH_MM, il demande 1,5 fois le pont minimal (étude brise-vue du 26/10/2026,
# §5 : 4 mm, 6 mm s'il est long). Valeurs provisoires, à confirmer par Oxymax.
LONG_BRIDGE_FACTOR = 1.5
LONG_BRIDGE_LENGTH_MM = 100.0


def _profile_rule(workshop, key):
    return (workshop or {}).get("rules", {}).get(key, {})


def _rule(key, settings_value, brief_value, workshop, thickness, process):
    measured = _profile_rule(workshop, key).get("measurement")
    if measured is not None:
        absolute, source = float(measured["value"]), "workshop_profile"
        status = workshop["rules"][key]["status"]
    elif brief_value is not None and brief_value == settings_value:
        absolute, source, status = float(settings_value), "cutting_brief", "provisional"
    else:
        absolute, source, status = float(settings_value), "default", "provisional"
    # Facteur déclaré par l'atelier pour son procédé, sinon la table provisoire.
    declared = _profile_rule(workshop, "thickness_factors").get("measurement")
    if declared is not None:
        factor, factor_source = float(declared[key]), "workshop_profile"
        factor_status = workshop["rules"]["thickness_factors"]["status"]
    else:
        factor = THICKNESS_FACTORS.get(process, THICKNESS_FACTORS[STRICTEST_PROCESS])[key]
        factor_source, factor_status = "default", "provisional"
    term = factor * thickness
    governed = "thickness" if term > absolute else "absolute"
    if governed == "absolute":
        cited, cited_status = source, status
    elif factor_source == "workshop_profile":
        cited, cited_status = "workshop_profile", factor_status
    else:
        cited, cited_status = "thickness_factor", "provisional"
    citation = {}
    if cited == "workshop_profile":
        row = workshop["rules"][key if governed == "absolute" else "thickness_factors"]
        citation = {k: row[v] for k, v in (("rule_reference","source"), ("rule_date","date")) if row.get(v)}
    return {**citation, "threshold_mm": max(absolute, term), "source": cited, "status": cited_status, "governing_term": governed,
            "absolute_mm": absolute, "absolute_source": source, "absolute_status": status, "thickness_factor": factor,
            "factor_source": factor_source, "factor_status": factor_status, "thickness_term_mm": term}


def _process(workshop, brief):
    """Procédé du profil atelier, sinon du brief, sinon à confirmer, avec sa provenance."""
    declared = _profile_rule(workshop, "process").get("measurement")
    if declared is not None and declared["process"] != "to_confirm":
        return declared["process"], "workshop_profile", workshop["rules"]["process"]["status"]
    if brief and brief["process"] != "to_confirm":
        return PROCESS_ALIASES.get(brief["process"], brief["process"]), "cutting_brief", "provisional"
    return "to_confirm", "default", "provisional"


def _declared(workshop, key, convert, fallback):
    """Mesure d'une rubrique du profil, convertie, avec sa provenance ; sinon la valeur provisoire."""
    measured = _profile_rule(workshop, key).get("measurement")
    if measured is None:
        return {"value": fallback, "source": "default", "status": "provisional"}
    return {"value": convert(measured), "source": "workshop_profile", "status": workshop["rules"][key]["status"]}


def _opening_rules(workshop):
    """Dégagement d'amorçage et largeur de fente, seulement quand l'atelier les a déclarés."""
    out = {}
    for key in ("lead_in", "slots"):
        measured = _profile_rule(workshop, key).get("measurement")
        if measured is not None:
            row = workshop["rules"][key]
            out[key] = {"threshold_mm": float(measured["value"]), "source": "workshop_profile", "status": row["status"],
                        **{k: row[v] for k, v in (("rule_reference", "source"), ("rule_date", "date")) if row.get(v)}}
    return out


def _sheet_use(workshop):
    """Rive à retrancher des formats et rotation d'un quart de tour, selon ce que l'atelier déclare."""
    placement = _profile_rule(workshop, "placement").get("measurement")
    if placement is None:
        return {"margin_mm": SHEET_MARGIN_MM}
    return {"margin_mm": 0.0 if placement["edges_deducted"] else float(placement["edge_mm"]),
            "margin_source": "workshop_profile", "margin_status": workshop["rules"]["placement"]["status"],
            "quarter_turn": placement["rotations"] in ("quarter_turns", "free")}


def analysis_rules(settings, workshop=None, brief=None, material=None, site=None):
    """Seuils d'analyse : mesures du profil atelier, sinon brief, sinon réglages.

    `workshop` est un profil validé (`workshop_profile.describe()["profile"]`),
    `brief` la spécification du brief de découpe. Chaque seuil vaut
    max(valeur absolue, k × épaisseur) selon le procédé. `material` (Material du
    projet) et `site` (bloc « Site et pose » du projet) accompagnent les seuils
    jusqu'aux indicateurs de tenue, qui les citent.
    """
    from .site_conditions import resolve as resolve_site
    from .workshop_profile import scoped, supplier_key
    profile_revision = (workshop or {}).get("revision")
    supplier = (brief or {}).get("supplier") or (workshop or {}).get("name")
    declared_process = _profile_rule(workshop, "process").get("measurement")
    incompatible = bool(workshop and brief and (
        (brief.get("supplier") and workshop.get("name") and supplier_key(brief["supplier"]) != supplier_key(workshop["name"]))
        or (declared_process and declared_process["process"] != "to_confirm" and brief.get("process") not in (None, "to_confirm")
            and PROCESS_ALIASES.get(brief["process"], brief["process"]) != declared_process["process"])))
    conflicting_profile = workshop if incompatible else None
    if incompatible:
        workshop = None
    process = _process(workshop, brief)[0]
    t = settings.thickness_mm
    # Une règle confirmée pour une autre nuance, épaisseur ou un autre procédé reste appliquée, mais
    # ne compte plus comme confirmée pour ce dossier.
    scope = {"grade": getattr(material, "grade", None) or (brief or {}).get("material"), "thickness_mm": t,
             "process": process}
    scope_used = {"scope": scope} if (workshop or {}).get("schema_version", 0) >= 7 else {}
    workshop = scoped(workshop, scope)
    process, process_source, process_status = _process(workshop, brief)
    bridges = _rule("bridges", settings.ligament_alert_mm, brief and brief["bridge_mm"], workshop, t, process)
    holes = _rule("holes", settings.hole_alert_mm, brief and brief["hole_mm"], workshop, t, process)
    # Sans mesure atelier, la distance au bord reprend le pont : la bordure
    # continue du brief reste contrôlée à part (BORDER_INTERRUPTED).
    borders = _rule("borders", settings.ligament_alert_mm, brief and brief["bridge_mm"], workshop, t, process)
    if conflicting_profile:
        conflict_process = _process(conflicting_profile, brief)[0]
        for key, effective in (("bridges", bridges), ("holes", holes), ("borders", borders)):
            alternate = _rule(key, effective["absolute_mm"], None, conflicting_profile, t, conflict_process)
            if alternate["threshold_mm"] > effective["threshold_mm"]:
                effective.update(alternate)
                effective.update(source="workshop_conflict", status="provisional",
                                 absolute_status="provisional", factor_status="provisional")
    thicknesses = None
    measured = (workshop or {}).get("rules", {}).get("thicknesses", {}).get("measurement")
    if measured is not None:
        thicknesses = {"minimum_mm": float(measured["minimum"]), "maximum_mm": float(measured["maximum"]),
                       "source": "workshop_profile", "status": workshop["rules"]["thicknesses"]["status"]}
    reference = (brief or {}).get("stock_reference")
    stock = {"stock_reference": reference, "stock_options": [], "stock_revision": None} if reference else {}
    if workshop and workshop.get("schema_version", 0) >= 5:
        from .workshop_profile import stock_matches
        grade = material.grade if material is not None else (brief or {}).get("material")
        stock = {"stock_reference": reference, "stock_revision": workshop["revision"], "stock_options": stock_matches(
            workshop, grade, t, process, settings.panel_width_mm, settings.panel_height_mm)}
        if brief and (supplier_key(brief.get("supplier","")) != supplier_key(workshop["name"]) or PROCESS_ALIASES.get(brief["process"], brief["process"]) != process):
            stock["stock_options"] = []
        if reference is not None:
            stock["stock_options"] = [row for row in stock["stock_options"] if row["reference"] == reference]
    formats = _declared(workshop, "sheet_formats", lambda m: [dict(f) for f in m["formats"]],
                        [dict(f) for f in DEFAULT_SHEET_FORMATS])
    density = _declared(workshop, "cut_density", lambda m: float(m["value"]), None)
    if density["source"] == "workshop_profile":
        row = workshop["rules"]["cut_density"]
        domain = row["measurement"].get("domain")
        if domain is None:
            density["status"] = "provisional"
        elif (domain["grade"] != (getattr(material,"grade",None) or (brief or {}).get("material"))
              or domain["thickness_mm"] != t or domain["process"] != process
              or domain["window_mm"] > min(settings.panel_width_mm, settings.panel_height_mm)):
            density = {"value":None, "source":"default", "status":"provisional", "outside_domain":True}
        else:
            density["window_mm"] = domain["window_mm"]
        if density["source"] == "workshop_profile":
            density.update(rule_reference=row.get("source", ""), rule_date=row.get("date", ""))
    long_bridges = {"threshold_mm": LONG_BRIDGE_FACTOR * bridges["threshold_mm"], "length_mm": LONG_BRIDGE_LENGTH_MM,
                    "factor": LONG_BRIDGE_FACTOR, "source": "long_bridge_factor", "status": "provisional"}
    declared_long = _profile_rule(workshop, "long_bridges").get("measurement")
    if declared_long is not None:
        # The workshop's own rule replaces the factor, never below the minimum bridge in force.
        long_bridges = {"threshold_mm": max(float(declared_long["value"]), bridges["threshold_mm"]),
                        "length_mm": float(declared_long["length_mm"]), "source": "workshop_profile",
                        "status": workshop["rules"]["long_bridges"]["status"]}
    open_area = _declared(workshop, "open_area", lambda m: float(m["value"]), None)
    handling = _declared(workshop, "handling", lambda m: float(m["value"]), None)
    from .oxymax_public import rule as published_rule
    published = published_rule(supplier)
    return {**stock, **scope_used, **({"published_capacity": published} if published else {}),
            **({"workshop_conflict": True, "stock_revision": profile_revision} if incompatible else {}), "process": process, "process_source": process_source, "process_status": process_status,
            "thickness_mm": t, "bridges": bridges, "holes": holes, "borders": borders, "long_bridges": long_bridges,
            "thicknesses": thicknesses, "material": material.to_dict() if material is not None else None,
            "sheet_formats": {"formats": formats["value"], **_sheet_use(workshop), "source": formats["source"],
                              "status": formats["status"]},
            "cut_density": density, "site": resolve_site(site),
            **_opening_rules(workshop),
            **({"open_area": open_area} if open_area["source"] == "workshop_profile" else {}),
            **({"handling": handling} if handling["source"] == "workshop_profile" else {})}


def sheet_fit(width_mm, height_mm, sheets):
    """Plus petit format de tôle qui contient le panneau, marge de bord comprise, et son
    orientation ("portrait" : panneau dans le sens du format, "rotated" : tourné d'un quart
    de tour) ; None si aucun ne convient."""
    margin = 2 * sheets["margin_mm"]
    fits = []
    for sheet in sheets["formats"]:
        w, h = sheet["width_mm"] - margin, sheet["height_mm"] - margin
        for orientation, (a, b) in (("portrait", (width_mm, height_mm)), ("rotated", (height_mm, width_mm))):
            if orientation == "rotated" and not sheets.get("quarter_turn", True):
                continue
            if a <= w + 1e-9 and b <= h + 1e-9:
                fits.append((sheet["width_mm"] * sheet["height_mm"], orientation != "portrait", dict(sheet), orientation))
    if not fits:
        return None
    _, _, sheet, orientation = min(fits, key=lambda item: item[:2])
    return {"sheet": sheet, "orientation": orientation}


def _cites(rule):
    return {**{k: rule[k] for k in ("rule_reference", "rule_date") if k in rule}, "threshold_mm": rule["threshold_mm"], "rule_source": rule["source"], "rule_status": rule["status"]}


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


def _disjoint_union(shapes, disjoint=False):
    """unary_union(shapes), without overlaying shapes known (`disjoint`) or found not to overlap.

    Interiors that do not overlap (shared points allowed) already form a valid MultiPolygon. A shape
    strictly inside another adds nothing to the union and is left out first."""
    if not disjoint and len(shapes) > 1:
        i, j = STRtree(shapes).query(shapes, predicate="contains_properly")
        inner = set(j[i != j].tolist())
        shapes = [shape for k, shape in enumerate(shapes) if k not in inner]
        i, j = STRtree(shapes).query(shapes, predicate="contains")
        disjoint = not np.any(i != j)
    return MultiPolygon(shapes) if disjoint else unary_union(shapes)


def _metal_residue(parts, opened, valid=False, *, openings=None):
    """Métal absent de l'ouverture morphologique (ses polygones `opened`), calculé contour par contour.

    Équivaut à geometry.difference(ouverture) sans superposer deux
    polygones à des milliers de trous : chaque trou de l'ouverture n'est
    comparé qu'aux trous du métal qu'il recouvre. Les trous d'une géométrie
    `valid` sont disjoints : ils ne sont pas réunis.
    """
    owners = STRtree(parts).query([o.representative_point() for o in opened], predicate="intersects") if opened else np.empty((2, 0))
    owned, seen = [[] for _ in parts], set()
    for o, p in owners.T:
        if o not in seen:
            seen.add(o)
            owned[p].append(opened[o])
    hole_indexes = openings.hole_indexes(parts) if openings is not None else [([Polygon(r) for r in part.interiors], None) for part in parts]
    pieces = []
    for part, mine, (holes, tree) in zip(parts, owned, hole_indexes):
        if holes and tree is None:
            tree = STRtree(holes)

        def minus_holes(region, enclosed=False):
            near = tree.query(region, predicate="intersects") if holes else []
            # Autour d'une seule ouverture convexe, le métal n'a que des angles
            # rentrants : l'ouverture ne laisse que des éclats d'arrondi.
            if enclosed and len(near) == 1 and _convex(holes[near[0]]):
                return Polygon()
            return region.difference(_disjoint_union([holes[i] for i in near], valid)) if len(near) else region

        # Composantes disjointes de l'ouverture : leurs contours extérieurs ne se chevauchent que par emboîtement.
        shells = [Polygon(o.exterior) for o in mine]
        nested = []
        if len(shells) > 1:
            outer, inner = STRtree(shells).query(shells, predicate="contains")
            nested = [shells[k] for k in np.unique(inner[outer != inner])]
        filled = _disjoint_union(shells)
        pieces.append(minus_holes(Polygon(part.exterior).difference(filled)))
        nested_tree = STRtree(nested) if nested else None
        for o in mine:
            for r in o.interiors:
                region = Polygon(r)
                residue = minus_holes(region, True)
                if nested_tree is not None and not residue.is_empty:
                    islands = nested_tree.query(region, predicate="covers")
                    if len(islands):
                        residue = residue.difference(_disjoint_union([nested[k] for k in islands]))
                pieces.append(residue)
    # Morceaux disjoints : chaque composante du reliquat tient dans un seul.
    return pieces


def _thin_zones(pieces, radius, admit=None, keep_short=False):
    """Zones plus fines que 2 × radius, par ouverture morphologique.

    Un coin convexe ordinaire laisse un reliquat plus court que 2 × radius ;
    les appelants ne retiennent que les zones allongées (languette, pointe)
    ou celles qui relient deux lobes (col). `admit` écarte une composante
    avant le nettoyage, coûteux sur un grand réseau de ponts.
    """
    eps = radius / 20
    min_area = eps * eps
    candidates = [c for piece in pieces for c in polygons(piece)]
    if not candidates:
        return [], eps
    arr = np.asarray(candidates, dtype=object)
    kept = arr[shapely.area(arr) >= min_area].tolist()
    zones = []
    for component in kept:
        if admit and not admit(component, eps):
            continue
        # Retire les éclats dus à l'approximation polygonale des arcs.
        cleaned = polygons(component.buffer(-eps).buffer(eps))
        if not cleaned and keep_short:
            cleaned = [component]
        zones.extend((zone, _length(zone)) for zone in cleaned)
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
    candidates = [(i, *entry) for i in sorted(near) for entry in near[i]]
    # Distances et plus courts segments de toutes les paires d'un coup, comme distance et nearest_points.
    mine = np.array([rings[i] for i, *_ in candidates], dtype=object)
    other = np.array([boundary for _, boundary, _, _ in candidates], dtype=object)
    gaps = shapely.distance(mine, other)
    close = gaps < np.array([rule["threshold_mm"] for *_, rule in candidates]) - 1e-9
    ends = shapely.get_coordinates(shapely.shortest_line(mine[close], other[close])).reshape(-1, 2, 2)
    middles = ((ends[:, 0] + ends[:, 1]) / 2).tolist()
    kept = [(label, rule, d) for (_, _, label, rule), d, keep in zip(candidates, gaps.tolist(), close) if keep]
    return [(label, rule, d, tuple(middle)) for (label, rule, d), middle in zip(kept, middles)]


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
        zones.extend([members[i] for i in group] for group in _groups(near.T, len(members)))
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


def inscribed_circles(holes):
    """Centre et rayon du plus grand cercle inscrit dans chaque ouverture, à une tolérance commune."""
    shapes = np.asarray(holes, dtype=object)
    x0, y0, x1, y1 = shapely.bounds(shapes).T
    tolerance = max(0.01, float(np.min(np.minimum(x1 - x0, y1 - y0))) / 200)
    lines = shapely.maximum_inscribed_circle(shapes, tolerance=tolerance)
    return shapely.get_coordinates(shapely.get_point(lines, 0)), shapely.length(lines), tolerance


def _declared_opening_findings(holes, rules):
    """Ajours trop petits pour l'amorçage ou fentes trop étroites, selon ce que l'atelier a déclaré."""
    centres, radii, tolerance = inscribed_circles(holes)
    lead_in, slots = rules.get("lead_in"), rules.get("slots")
    out = []
    for k in np.argsort(radii, kind="stable"):
        radius, centre = float(radii[k]), centres[k].tolist()
        if lead_in and radius < lead_in["threshold_mm"] - tolerance:
            out.append(finding("LEAD_IN_CLEARANCE", "warning",
                "Ajour trop petit pour le dégagement d'amorçage déclaré par l'atelier.",
                centre, clearance_mm=radius, **_cites(lead_in)))
        if slots and 2 * radius < slots["threshold_mm"] - 2 * tolerance and _length(holes[k]) >= 6 * radius:
            out.append(finding("NARROW_SLOT", "warning",
                "Fente plus étroite que la largeur déclarée par l'atelier.",
                centre, inscribed_width_mm=2 * radius, length_mm=_length(holes[k]), **_cites(slots)))
    return out[:MAX_FINDINGS_PER_CODE]


def _blunt_convex(polygon, minimum_angle_deg=60):
    """Ouverture convexe sans angle aigu : ni col ni pointe possible."""
    if not _convex(polygon):
        return False
    xy = np.asarray(polygon.exterior.coords)[:-1]
    before, after = np.roll(xy, 1, axis=0) - xy, np.roll(xy, -1, axis=0) - xy
    cosine = (before * after).sum(axis=1) / (np.linalg.norm(before, axis=1) * np.linalg.norm(after, axis=1))
    return bool(np.all(cosine <= math.cos(math.radians(minimum_angle_deg))))


def _blunt_convex_all(holes, minimum_angle_deg=60):
    """_blunt_convex de chaque ouverture, en une passe sur tous les sommets."""
    holes = np.asarray(holes, dtype=object)
    area = shapely.area(holes)
    convex = shapely.area(shapely.convex_hull(holes)) - area <= 1e-9 * area
    xy, ring = shapely.get_coordinates(shapely.get_exterior_ring(holes), return_index=True)
    # Sans le point de fermeture ; voisins pris en boucle sur chaque contour, comme np.roll.
    closing = np.r_[ring[1:] != ring[:-1], True]
    xy, ring = xy[~closing], ring[~closing]
    _, first, count = np.unique(ring, return_index=True, return_counts=True)
    start, size = np.repeat(first, count), np.repeat(count, count)
    position = np.arange(len(xy)) - start
    before = xy[start + (position - 1) % size] - xy
    after = xy[start + (position + 1) % size] - xy
    with np.errstate(divide="ignore", invalid="ignore"):
        cosine = (before * after).sum(axis=1) / (np.linalg.norm(before, axis=1) * np.linalg.norm(after, axis=1))
    sharp = np.bincount(ring, ~(cosine <= math.cos(math.radians(minimum_angle_deg))), len(holes)) > 0
    return convex & ~sharp


_CUTOUT_CACHE_SIZE = 512
_cutout_cache = OrderedDict()
_cutout_cache_lock = threading.Lock()


def _cutout_cache_key(hole, rule):
    return (
        shapely.to_wkb(hole, byte_order=1, include_srid=False),
        rule["threshold_mm"],
        rule["source"],
        rule["status"],
        rule.get("rule_reference"),
        rule.get("rule_date"),
    )


def _all_cutout_findings(holes, rule):
    """_cutout_findings de chaque ouverture, dans l'ordre. Les érosions sont calculées ensemble ;
    une ouverture convexe émoussée qui garde un seul lobe n'a pas de constat.

    C3 : chaque ouverture strictement identique (même WKB et mêmes paramètres de règle)
    réutilise ses constats exacts depuis le cache borné, sans changer l'ordre ni les valeurs."""
    if not holes:
        return []
    keys = [_cutout_cache_key(hole, rule) for hole in holes]
    cached_by_idx = {}
    missed_indices = []
    with _cutout_cache_lock:
        for idx, key in enumerate(keys):
            hit = _cutout_cache.get(key)
            if hit is not None:
                _cutout_cache.move_to_end(key)
                cached_by_idx[idx] = copy.deepcopy(hit)
            else:
                missed_indices.append(idx)

    if missed_indices:
        missed_holes = [holes[idx] for idx in missed_indices]
        cores = _buffers(missed_holes, -rule["threshold_mm"] / 2)
        plain = ~shapely.is_empty(cores) & (shapely.get_num_geometries(cores) == 1) & _blunt_convex_all(missed_holes)
        computed = {}
        for idx, hole, core, skip in zip(missed_indices, missed_holes, cores, plain):
            rows = [] if skip else _cutout_findings(hole, rule, core)
            computed[idx] = rows
            cached_by_idx[idx] = rows
        with _cutout_cache_lock:
            for idx, rows in computed.items():
                key = keys[idx]
                _cutout_cache[key] = copy.deepcopy(rows)
                while len(_cutout_cache) > _CUTOUT_CACHE_SIZE:
                    _cutout_cache.popitem(last=False)

    return [row for idx in range(len(holes)) for row in cached_by_idx[idx]]


def _touching(lobes, zone, reach):
    """Nombre de lobes (préparés) à `reach` au plus de la zone, comme avec `distance() <= reach`."""
    sure = shapely.dwithin(lobes, zone, reach * (1 - 1e-9))
    edge = shapely.dwithin(lobes, zone, reach * (1 + 1e-9)) & ~sure
    return int(sure.sum()) + sum(zone.distance(lobes[i]) <= reach for i in np.flatnonzero(edge))


def _cutout_findings(hole, rule, core=None):
    """Érosion de l'ouverture de la moitié de l'ouverture minimale (`core`, si déjà calculée)."""
    radius = rule["threshold_mm"] / 2
    core = hole.buffer(-radius) if core is None else core
    lobes = polygons(core)
    if not lobes:
        inscribed = shapely.maximum_inscribed_circle(hole, radius / 50).length * 2
        return [finding("SMALL_CUTOUT", "warning", "Ouverture étroite à vérifier avec l'atelier.",
            hole.representative_point().coords[0], inscribed_width_mm=inscribed, **_cites(rule))]
    if len(lobes) == 1 and _blunt_convex(hole):
        return []
    necks, tips = [], []
    zones, eps = _thin_zones([hole.difference(core.buffer(radius))], radius)
    reach = 1.1 * radius + eps
    # Des centaines de zones face à des lobes de milliers de points : les lobes préparés tranchent
    # presque tout, la distance exacte ne sert qu'à la limite même du seuil.
    if len(lobes) > 1:
        shapely.prepare(lobes)
    for zone, length in zones:
        if len(lobes) > 1 and _touching(lobes, zone, reach) >= 2:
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


def _neck_section(zone, segments, tree, metal, radius):
    """Shortest interior chord between opposing boundary segments near the neck."""
    local = [segments[k] for k in tree.query(zone, predicate="dwithin", distance=radius)]
    candidates = []
    i, j = STRtree(local).query(local, predicate="dwithin", distance=2 * radius)
    for first, second in zip(i[i < j], j[i < j]):
        a, b = local[first], local[second]
        if a.intersects(b):
            continue
        va = np.subtract(a.coords[-1], a.coords[0]) / a.length
        vb = np.subtract(b.coords[-1], b.coords[0]) / b.length
        if va @ vb > -0.7:
            continue
        chord = shapely.shortest_line(a, b)
        if va @ vb < -0.999999999:
            # Parallel banks have a continuum of minima. Use the middle of their overlap.
            lo, hi = sorted(np.subtract(pt, a.coords[0]) @ va for pt in b.coords)
            lo, hi = max(lo, 0), min(hi, a.length)
            if hi <= lo:
                continue
            chord = shapely.shortest_line(a.interpolate((lo + hi) / 2), b)
        width = chord.length
        if width < 1e-8:
            continue
        direction = np.subtract(chord.coords[-1], chord.coords[0]) / width
        if max(abs(direction @ va), abs(direction @ vb)) > 0.35:
            continue
        mid = chord.interpolate(0.5, normalized=True)
        if zone.distance(mid) <= radius and metal.contains(mid) and metal.covers(chord):
            candidates.append((width, mid.distance(zone.centroid), mid.coords[0]))
    if candidates:
        width, _, position = min(candidates)
        return position, width
    return None


def _thin_metal(parts, openings, rule, valid=False):
    """Languettes, porte-à-faux et pointes : métal plus fin que le pont minimal.

    Une zone mince bordée par deux contours distincts est un pont entre
    découpes, déjà signalé par CLOSE_CUTS.
    """
    rings = [LinearRing(r) for p in parts for r in [p.exterior, *p.interiors]]
    tree = STRtree(rings)

    def touched_ring(zone, eps):
        shapely.prepare(zone)
        x0, y0, x1, y1 = zone.bounds
        found = None
        for i in tree.query(box(x0 - 2*eps, y0 - 2*eps, x1 + 2*eps, y1 + 2*eps)):
            if shapely.dwithin(zone, rings[i], 2 * eps):
                if found is not None:
                    return -1
                found = int(i)
        return found

    def single_contour(zone, eps):
        return touched_ring(zone, eps) != -1

    def ring_edges(index):
        if index not in edge_indexes:
            vertices = list(rings[index].coords)
            segs = [LineString((v, w)) for v, w in zip(vertices, vertices[1:]) if v != w]
            edge_indexes[index] = (segs, STRtree(segs))
        return edge_indexes[index]

    radius = rule["threshold_mm"] / 2
    lobes = openings.opened(radius)
    tree_lobes = STRtree(lobes) if len(lobes) > 1 else None
    zones, eps = _thin_zones(
        _metal_residue(parts, lobes, valid, openings=openings), radius, single_contour, keep_short=tree_lobes is not None
    )
    edge_indexes = {}
    out = []
    for zone, length in zones:
        ring_idx = touched_ring(zone, eps)
        if ring_idx == -1:
            continue
        near = tree_lobes.query(zone, predicate="dwithin", distance=2 * eps) if tree_lobes is not None else []
        if len(near) >= 2:
            if ring_idx is not None:
                segs, seg_tree = ring_edges(ring_idx)
                section = _neck_section(zone, segs, seg_tree, openings.geometry, radius)
            else:
                section = None
            position = zone.representative_point().coords[0]
            evidence = {"length_mm": length, "mean_width_mm": zone.area / length, "slenderness": length**2 / zone.area}
            if section:
                position, width = section
                if width >= 2 * radius - 1e-8:
                    continue
                evidence["measured_width_mm"] = width
            out.append(finding("THIN_METAL", "warning", "Col de métal à examiner entre deux zones de métal.",
                               position, **evidence, **_cites(rule)))
            continue
        if length < 2 * radius:
            continue
        width = zone.area / length
        out.append(finding("THIN_METAL", "warning",
            "Zone de métal plus fine que le pont minimal (languette, pointe ou porte-à-faux) : risque de pliage.",
            zone.representative_point().coords[0], length_mm=length, mean_width_mm=width,
            slenderness=length / width if width else None, **_cites(rule)))
    # Short notches can disappear when two independent eroded lobes expand again.
    # Test a real cut through their shared neighbourhood before attributing a width.
    cores = polygons(openings.core(radius))
    if len(cores) > len(parts):
        left, right = STRtree(cores).query(cores, predicate="dwithin", distance=3*radius + eps)
        for a, b in zip(left[left < right], right[left < right]):
            gap = shapely.shortest_line(cores[a], cores[b])
            centre = gap.interpolate(0.5, normalized=True)
            nearby = tree.query(centre, predicate="dwithin", distance=2*radius)
            if len(nearby) != 1:
                continue
            _, edges = ring_edges(int(nearby[0]))
            segments = edges.geometries[sorted(edges.query(centre, predicate="dwithin", distance=2*radius))]
            # If this metal path between cores survives the cut, the cores remain connected.
            direct_path = openings.geometry.covers(gap)
            slit_radius = max(1e-7, radius*1e-7)
            chords = []
            for idx, edge in enumerate(segments):
                for other in segments[idx+1:]:
                    if edge.intersects(other):
                        continue
                    chord = shapely.shortest_line(edge, other)
                    if 1e-8 < chord.length < 2*radius - 1e-8 and openings.geometry.covers(chord):
                        chords.append(chord)
            for chord in sorted(chords, key=lambda c: (c.length, c.distance(centre))):
                if direct_path and chord.distance(gap) > slit_radius:
                    continue
                mid = chord.interpolate(0.5, normalized=True)
                if not openings.geometry.contains(mid):
                    continue
                core_a, core_b = cores[a].representative_point(), cores[b].representative_point()
                pieces = polygons(openings.geometry.difference(chord.buffer(max(1e-7, radius*1e-7))))
                if any(part.contains(core_a) and part.contains(core_b) for part in pieces):
                    continue
                existing = next((f for f in out if math.dist(f["position_mm"], mid.coords[0]) <= 2*radius), None)
                if existing is None:
                    out.append(finding("THIN_METAL", "warning", "Col de métal mesuré entre deux zones de métal.",
                                       mid.coords[0], measured_width_mm=chord.length, **_cites(rule)))
                elif existing["evidence"].get("measured_width_mm", math.inf) > chord.length + 1e-8:
                    existing.update(position_mm=list(mid.coords[0]))
                    existing["evidence"]["measured_width_mm"] = chord.length
                break
    return out


def _long_bridges(parts, openings, bridge, rule, valid=False):
    """Ponts entre deux contours, au moins aussi larges que le pont minimal mais plus fins
    que le seuil des ponts longs, sur plus de `rule["length_mm"]`.

    Les ponts plus fins que le minimum relèvent déjà de CLOSE_CUTS ; une zone tenue par
    un seul contour (languette, pointe) relève de THIN_METAL.

    Un pont plus long que `rule["length_mm"]` longe ses deux contours : seuls comptent ceux
    dont l'encombrement atteint cette longueur, moins un seuil à chaque bout. Les petits trous
    d'un motif dense n'en sont pas ; sans deux tels contours, ni ouverture ni nettoyage du
    réseau de ponts courts qu'ils dessinent, le plus coûteux de l'analyse (bilan du 28/10, B2)."""
    rings = [LinearRing(r) for p in parts for r in [p.exterior, *p.interiors]]
    x0, y0, x1, y1 = shapely.bounds(rings).T if rings else np.empty((4, 0))
    reach = rule["length_mm"] - 2 * rule["threshold_mm"]
    rings = [ring for ring, diagonal in zip(rings, np.hypot(x1 - x0, y1 - y0)) if diagonal >= reach]
    if len(rings) < 2:
        return []
    tree = STRtree(rings)

    def two_contours(zone, eps):
        shapely.prepare(zone)
        x0, y0, x1, y1 = zone.bounds
        touching = 0
        for i in tree.query(box(x0 - 2*eps, y0 - 2*eps, x1 + 2*eps, y1 + 2*eps)):
            touching += shapely.dwithin(zone, rings[i], 2 * eps)
            if touching >= 2:
                return True
        return False

    radius = rule["threshold_mm"] / 2
    zones, _ = _thin_zones(
        _metal_residue(parts, openings.opened(radius), valid, openings=openings), radius, two_contours
    )
    out = []
    for zone, length in zones:
        width = zone.area / length if length else 0
        # A mean width beyond the long-bridge threshold is a network of short bridges, not one long bridge.
        if length <= rule["length_mm"] or not bridge["threshold_mm"] <= width < rule["threshold_mm"]:
            continue
        threshold = f"{rule['threshold_mm']:.1f}".replace(".", ",").removesuffix(",0")
        out.append(finding("LONG_BRIDGE", "warning",
            f"Pont long : sur plus de {rule['length_mm']:.0f} mm, il demande {threshold} mm "
            "de large pour ne pas vibrer ni se voiler à la découpe.",
            zone.representative_point().coords[0], length_mm=length, mean_width_mm=width,
            minimum_length_mm=rule["length_mm"], **_cites(rule)))
    return out


# Analyses déjà faites dans ce processus, au plus CACHE_SIZE, la plus ancienne consultée sortant la première.
CACHE_SIZE = 16
_analyses = OrderedDict()
_analyses_lock = threading.Lock()
_cache_hits = 0
_cache_misses = 0
_cache_seen_keys = set()


# A pixel is at most this large on a traced panel; ten steps cannot come from a drawn corner or two.
STEP_LIMIT_MM = 3.0
MIN_STEPS = 10


def _stepped_contours(parts):
    """The staircase an image leaves when its pixels are followed: short horizontal and vertical edges
    turning left, right, left. A drawn motif has corners, never such a run of tiny alternating ones."""
    count, lengths, position = 0, [], None
    for part in parts:
        for ring in (part.exterior, *part.interiors):
            points = np.asarray(ring.coords)
            dx, dy = np.diff(points[:, :2], axis=0).T
            if len(dx) < 8:
                continue
            length = np.hypot(dx, dy)
            short = (np.minimum(np.abs(dx), np.abs(dy)) <= 1e-6) & (length <= STEP_LIMIT_MM)
            upright = np.abs(dx) <= 1e-6
            corner = short & np.roll(short, -1) & (upright != np.roll(upright, -1))
            turn = np.sign(dx * np.roll(dy, -1) - dy * np.roll(dx, -1)) * corner
            steps = np.flatnonzero((turn != 0) & (np.roll(turn, -1) == -turn) & (np.roll(turn, -2) == turn))
            if not len(steps):
                continue
            count += len(steps)
            lengths.append(length[steps])
            position = position or [float(v) for v in points[steps[0]][:2]]
    if count < MIN_STEPS:
        return []
    size = float(np.median(np.concatenate(lengths)))
    return [finding("STEPPED_CONTOUR", "warning",
        "Contour en marches d'escalier : le tracé suit les pixels d'une image et la découpe les suivrait aussi. "
        "Réimportez l'image d'origine, ou lissez le contour dans votre logiciel de dessin.",
        position, steps=count, step_mm=size, rule_source="default", rule_status="provisional")]


def analysis_cache_stats():
    """Return process-wide hit/miss/distinct-key counters for the 16-entry geometry analysis cache."""
    with _analyses_lock:
        return {
            "capacity": CACHE_SIZE,
            "entries": len(_analyses),
            "hits": _cache_hits,
            "misses": _cache_misses,
            "distinct_keys": len(_cache_seen_keys),
        }


def reset_analysis_cache():
    """Clear cached analyses and reset hit/miss/distinct-key counters (tests and diagnostics)."""
    global _cache_hits, _cache_misses
    with _analyses_lock:
        _analyses.clear()
        _cache_hits = 0
        _cache_misses = 0
        _cache_seen_keys.clear()
    with _cutout_cache_lock:
        _cutout_cache.clear()


def fingerprint(geometry, settings, rules, material=None, *, scope=None):
    """Empreinte d'une analyse : WKB de la géométrie, réglages, seuils (matière et site compris), matière et portée."""
    digest = hashlib.sha256(shapely.to_wkb(geometry, byte_order=1, include_srid=False))
    material = material.to_dict() if hasattr(material, "to_dict") else material
    digest.update(
        json.dumps(
            {"settings": asdict(settings), "rules": rules, "material": material, **({"scope": scope} if scope is not None else {})},
            sort_keys=True,
        ).encode()
    )
    return digest.hexdigest()


def metal_signature(geometry):
    return hashlib.sha256(shapely.normalize(geometry).wkb).hexdigest()


def analyze(geometry, settings, rules=None, material=None, *, scope=None, force_recalculate=False):
    """Constats et métriques d'un panneau. La matière vient de `material`, sinon des seuils
    (`rules["material"]`), sinon des défauts provisoires des indicateurs de tenue.

    Une analyse déjà faite dans ce processus avec la même empreinte est rendue sans
    recalcul ; chaque appel reçoit sa propre copie, que l'appelant peut compléter."""
    global _cache_hits, _cache_misses
    rules = rules or analysis_rules(settings)
    if "stock_geometry" in rules:
        signature = metal_signature(geometry)
        bindings = rules["stock_geometry"]
        rules = {**rules, "stock_options": [{**r, "availability": "quote"} if r["availability"] == "confirmed" and signature not in bindings.get(r["reference"], []) else r
                                             for r in rules.get("stock_options", [])]}
    key = fingerprint(geometry, settings, rules, material, scope=scope)
    cached = None
    if not force_recalculate:
        with _analyses_lock:
            cached = _analyses.get(key)
            if cached is not None:
                _analyses.move_to_end(key)
                _cache_hits += 1
    if cached is not None:
        return copy.deepcopy(cached)
    result = _analyze(geometry, settings, rules, material)
    if not force_recalculate:
        # A copy: the result holds the caller's rules, and callers add their own findings.
        with _analyses_lock:
            _cache_misses += 1
            _cache_seen_keys.add(key)
            _analyses[key] = copy.deepcopy(result)
            while len(_analyses) > CACHE_SIZE:
                _analyses.popitem(last=False)
    return result


def _analyze(geometry, settings, rules, material):
    from .flatness import DEFAULTS, flatness
    from .occlusion import occlusion
    if material is None:
        material = rules.get("material")
    bridge, cutout, border = rules["bridges"], rules["holes"], rules["borders"]
    parts = polygons(geometry)
    # The cantilever opening, often the longest step, runs meanwhile; same radius, same opening.
    openings = Openings(geometry)
    if parts:
        openings.prefetch(DEFAULTS["cantilever_width_mm"] / 2)
    findings = []
    if not parts:
        findings.append(finding("EMPTY", "error", "Aucun métal dans ce panneau."))
    valid = geometry.is_valid
    if not valid:
        findings.append(finding("INVALID", "error", "Géométrie non valide."))
    if len(parts) > 1:
        for p in sorted(parts, key=lambda p: p.area)[:-1]:
            findings.append(finding("DISCONNECTED_METAL", "error",
                "Morceau de métal détaché : il ne fait pas partie d'une pièce continue.",
                p.representative_point().coords[0], area_mm2=p.area))
    if "stock_options" in rules and not any(r["availability"] == "confirmed" for r in rules["stock_options"]):
        findings.append(finding("STOCK_TO_CONFIRM", "warning",
            "Disponibilité à confirmer pour cette nuance, épaisseur, format utile et procédé.",
            profile_revision=rules["stock_revision"], thickness_mm=settings.thickness_mm,
            rule_source="workshop_profile", rule_status="provisional"))
    if rules["cut_density"].get("outside_domain"):
        findings.append(finding("CUT_DENSITY_OUTSIDE_DOMAIN","warning",
            "La limite thermique de l’atelier ne couvre pas cette nuance, cette épaisseur, ce procédé ou cette fenêtre. Le risque de voile reste à confirmer.",
            rule_source="default",rule_status="provisional"))
    if rules.get("workshop_conflict"):
        findings.append(finding("WORKSHOP_CONFLICT", "warning",
            "Le procédé ou le fournisseur du brief diffère du profil chargé. Règles du brief à confirmer avec l’atelier."))
    thickness = rules["thicknesses"]
    if thickness and not thickness["minimum_mm"] <= settings.thickness_mm <= thickness["maximum_mm"]:
        findings.append(finding("THICKNESS_OUTSIDE_PROFILE", "warning",
            "Épaisseur du projet hors de la plage d'épaisseurs du profil atelier.",
            thickness_mm=settings.thickness_mm, minimum_mm=thickness["minimum_mm"],
            maximum_mm=thickness["maximum_mm"], rule_source=thickness["source"], rule_status=thickness["status"]))
    # First: these steps cause part of the findings below, and a new trace lifts them together.
    findings.extend(_stepped_contours(parts))
    # Distances entre contours distincts : vrais espacements géométriques ;
    # les cols internes d'un même contour relèvent de l'érosion ci-dessous.
    cutouts = [Polygon(r) for p in parts for r in p.interiors]
    findings.extend(_close_cut_findings([gap for p in parts for gap in _close_cuts(p, bridge, border)]))
    findings.extend(_all_cutout_findings(cutouts, cutout))
    if cutouts and ("lead_in" in rules or "slots" in rules):
        findings.extend(_declared_opening_findings(cutouts, rules))
    # Érosion = indicateur de fragilité, pas une mesure FEM,
    # ni un certificat de largeur minimale de tous les ligaments.
    radius = bridge["threshold_mm"]/2
    erosion = openings.core(radius)
    eroded_parts = polygons(erosion)
    if (parts and len(eroded_parts) > len(parts)
            and len(polygons(openings.core(max(0, radius-1e-6)))) > len(parts)):
        findings.append(finding("EROSION_DISCONNECTION", "warning",
            "L'érosion du métal sépare la pièce : pont étroit possible. Analyse heuristique.",
            radius_mm=radius, components_after=len(eroded_parts), **_cites(bridge)))
    if parts and erosion.is_empty:
        findings.append(finding("EROSION_COLLAPSE", "warning", "Toute la pièce disparaît sous l'érosion de contrôle.",
            radius_mm=radius, **_cites(bridge)))
    if parts:
        findings.extend(_thin_metal(*_steady(parts, openings, radius), bridge, valid))
    # Analyses enregistrées avant cette règle : leurs seuils n'ont pas de ponts longs.
    if parts and "long_bridges" in rules:
        findings.extend(_long_bridges(parts, openings, bridge, rules["long_bridges"], valid))
    if parts:
        from .oxymax_public import findings as published_findings
        findings.extend(published_findings(rules.get("published_capacity"), settings.panel_width_mm,
                                           settings.panel_height_mm, settings.thickness_mm, finding))
    sheets = rules.get("sheet_formats")
    if parts and sheets and sheet_fit(settings.panel_width_mm, settings.panel_height_mm, sheets) is None:
        largest = max(sheets["formats"], key=lambda f: f["width_mm"] * f["height_mm"])
        findings.append(finding("SHEET_FORMAT", "warning",
            "Panneau plus grand que les formats de tôle " + ("du profil atelier." if sheets["source"] == "workshop_profile"
                                                             else "courants (liste provisoire)."),
            width_mm=settings.panel_width_mm, height_mm=settings.panel_height_mm,
            largest_sheet_mm=[largest["width_mm"], largest["height_mm"]], margin_mm=sheets["margin_mm"],
            rule_source=sheets["source"], rule_status=sheets["status"]))
    # Planéité et rigidité : indicateurs rapides, voir flatness.py.
    flat, flat_findings = (flatness(geometry, settings, thin_metal_mm=bridge["threshold_mm"], material=material,
                                    site=rules.get("site"), cut_density=rules.get("cut_density"), openings=openings,
                                    open_area=rules.get("open_area"), handling=rules.get("handling"),
                                    corner_placement=rules.get("corner_placement"))
                           if parts else (None, []))
    findings.extend(flat_findings)
    if rules.get("image_reading"):
        from .image_reading import doubt_message
        findings.append(finding("IMAGE_READING", "warning", doubt_message(rules["image_reading"]),
                                **rules["image_reading"]))
    # Une seule densité, donc un seul chiffre de masse, pour le rapport et les indicateurs.
    density_kg_m3 = flat["density_kg_m3"] if flat else settings.density_kg_m3
    area = geometry.area
    gross = settings.panel_width_mm * settings.panel_height_mm
    center = list(geometry.centroid.coords[0]) if area else None
    keys = ("bridges", "holes", "borders")
    # A confirmed profile stays confirmed when k × thickness governs; only the factor is provisional,
    # unless the profile declares and confirms its own factors.
    profile = all(rules[k]["absolute_source"] == "workshop_profile" and rules[k].get("absolute_status", rules[k]["status"]) == "confirmed"
                  for k in keys)
    confirmed = profile and all(rules[k]["source"] == "workshop_profile" and rules[k]["status"] == "confirmed"
                                for k in keys)
    profile_with_factors = profile and not confirmed
    result = {
        "geometry_status": "rejected" if any(f["severity"] == "error" for f in findings)
            else "review_required" if findings else "checked_in_supported_scope",
        "manufacturing_status": "not_evaluated_supplier_profile_unconfirmed",
        "mechanical_status": "not_evaluated",
        "metrics": {"metal_area_mm2": area, "open_area_percent": 100*(1-area/gross),
            "mass_kg": area * settings.thickness_mm * density_kg_m3 * 1e-9,
            "centroid_mm": center, "cut_length_mm": geometry.boundary.length,
            "metal_components": len(parts), "holes": len(cutouts),
            "closed_cut_contours": len(parts)+len(cutouts), "flatness": flat,
            "occlusion": occlusion(geometry, settings.panel_width_mm, settings.panel_height_mm, settings.thickness_mm)},
        "rules": rules,
        "findings": findings,
        "limitations": ["Seuils du profil atelier confirmé, sans accord de fabrication." if confirmed
                else "Seuils du profil atelier confirmé ; facteurs d'épaisseur provisoires, à confirmer par Oxymax."
                if profile_with_factors else "Seuils de démonstration non approuvés par Oxymax.",
            "Les distances entre contours et l'érosion ne détectent pas toutes les faiblesses mécaniques.",
            "Masse hors cadre, retours, poteaux et fixations.",
            "Flèche et contrainte au vent : poutre entre appuis linéaires, sans effet de plaque ni fatigue ; "
            "à confirmer par un calcul pour le site."
            + (f" Site et pose : {flat['site_text']}." if flat else "")
            + (f" Limite élastique : {flat['yield_source_text']}." if flat else ""),
            "Nombre de contours distinct du nombre réel d'amorçages choisi par la FAO."]}
    pixel_mm = rules.get("source_mm_per_pixel")
    if pixel_mm:
        for item in findings:
            evidence = item["evidence"]
            width = evidence.get("measured_width_mm", evidence.get("measured_gap_mm"))
            if width is None and item["code"] in {"DISCONNECTED_METAL", "EROSION_DISCONNECTION", "THIN_METAL"}:
                # No local chord for this finding. Express only the inspection threshold in pixels.
                width = bridge["threshold_mm"]
                key = "bridge_threshold_px"
            else:
                key = "measured_metal_px"
            if width is not None and width / pixel_mm < 4:
                evidence.update(source_mm_per_pixel=pixel_mm, **{key: width / pixel_mm})
                item["message"] += " Vérifier le raccord sur la photo originale ou sur le DXF avant toute retouche (repère de lecture : quatre pixels)."
    # Verdict par critère ; à recalculer par verdict.attach quand un appelant ajoute des constats.
    from .verdict import attach
    return attach(result, (settings.panel_width_mm, settings.panel_height_mm))
