"""Indicateurs rapides de planéité et de rigidité, toujours calculés.

Ils ne remplacent ni la FEM ni l'avis de l'atelier : ce sont des ordres de
grandeur pour repérer, avant tout calcul, un panneau trop ajouré, trop dense
en découpes (voile thermique à la découpe) ou trop souple sous le vent.

- Ajour local : part de vide dans une fenêtre carrée glissante.
- Densité de coupe : longueur de coupe par m² dans la même fenêtre. Une forte
  densité concentre la chaleur de découpe et voile les tôles minces.
- Flèche et contrainte sous vent : poutre d'Euler-Bernoulli de la largeur du
  panneau, entre deux appuis linéaires. La contrainte est calculée sous la pression
  de calcul vent × coefficient × γ, la flèche sous vent × coefficient (sans γ). Le
  coefficient vaut cp_net pour un panneau à 80 % de plein ou plus (mur plein), et
  2,0 × taux de plein en dessous (paroi ajourée traitée en treillis, EN 1991-1-4
  §7.4.3 et §7.11), sans dépasser cp_net ; ces valeurs
  et les appuis viennent du bloc « Site et pose » du projet (site_conditions.py). L'inertie de chaque section suit le
  métal réellement traversé (I(x) = t³/12 × hauteur de métal en x) ; la flèche
  à mi-portée vient de la méthode de la charge unité. Même calcul entre les
  bords haut et bas. Les effets de plaque (bords libres, appuis ponctuels) et
  la transmission locale des efforts par les ponts sont ignorés.

Les deux premiers indicateurs sont des moyennes par fenêtre, lues sur un
raster. Les sections de la poutre sont mesurées sur les contours eux-mêmes :
un pont plus fin que le pas du raster compte pour sa largeur exacte.
"""

from collections import OrderedDict
import hashlib
import math
import threading
from typing import NamedTuple

import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Polygon

from .geometry import finding, polygons
from .mechanical_case import Material, strict
from .site_conditions import SUPPORTS, check_embedment, describe as describe_site, resolve as resolve_site

# Valeurs par défaut explicites, toutes provisoires et citées comme telles. La matière du
# projet, quand elle est fournie, remplace le module, la limite élastique et la densité.
DEFAULTS = {
    "window_mm": 150.0,
    "wind_pressure_kN_m2": 0.6,
    "E_MPa": 210000.0,
    # S355J2W (acier autopatinable, EN 10025-5), épaisseurs ≤ 16 mm.
    "yield_MPa": 355.0,
    "deflection_ratio": 100.0,
    # Densité de coupe tolérée par mm d'épaisseur (3 mm → 60 m/m², 2 mm → 40 m/m²) :
    # ordre de grandeur choisi pour ne viser que les réseaux extrêmes, à confirmer par Oxymax.
    "cut_density_m_per_m2_per_mm": 20.0,
    # Ajour global au-delà duquel le voilage à la découpe devient nettement plus probable
    # (étude brise-vue du 26/10/2026, §4), à confirmer par Oxymax.
    "max_open_percent": 50.0,
    "handling_kg": 25.0,
    # Un tronçon ne porte la flexion que s'il est continu dans le sens de la portée
    # sur au moins portée / 15 (60 mm pour 900 mm) : dents, feuilles et tiges ne comptent pas.
    "load_path_fraction": 1 / 15,
    # Poussée de la main en bout de languette ou de branche, et largeur jusqu'à laquelle
    # une partie mince est examinée comme un porte-à-faux.
    "hand_force_N": 50.0,
    "cantilever_width_mm": 40.0,
    # Sections de la poutre sur chaque portée, et pas des lignes qui jugent la continuité.
    "section_samples": 360,
    "continuity_step_mm": 0.5,
}
MAX_CELLS = 400_000
CONTACT_MM = 0.5
YIELD_SOURCES = {
    "provisional_default": "S355J2W (EN 10025-5, t ≤ 16 mm) : valeur provisoire par défaut, pas celle du projet",
    "missing_from_project_material": "Limite élastique non renseignée dans la matière du projet",
}


def _grid(width, height, window):
    """Raster couvrant exactement le panneau : au plus MAX_CELLS cellules, au moins 10 par fenêtre."""
    step = min(max(math.sqrt(width * height / MAX_CELLS), 0.5), window / 10)
    nx, ny = max(1, math.ceil(width / step)), max(1, math.ceil(height / step))
    return width / nx, height / ny, nx, ny


_GRID_CACHE_SIZE = 8
_grid_coords_cache = OrderedDict()
_mask_cache = OrderedDict()
_mask_cache_lock = threading.Lock()


def _grid_coords(dx, dy, nx, ny):
    key = (dx, dy, nx, ny)
    with _mask_cache_lock:
        hit = _grid_coords_cache.get(key)
        if hit is not None:
            _grid_coords_cache.move_to_end(key)
            return hit
    gx, gy = np.meshgrid((np.arange(nx) + 0.5) * dx, (np.arange(ny) + 0.5) * dy)
    with _mask_cache_lock:
        _grid_coords_cache[key] = (gx, gy)
        while len(_grid_coords_cache) > _GRID_CACHE_SIZE:
            _grid_coords_cache.popitem(last=False)
    return gx, gy


def metal_mask(geometry, dx, dy, nx, ny):
    """Centre de chaque cellule dans le métal ; lignes = y croissant.

    C3 : réutilise la grille de coordonnées et le masque binaire si la géométrie (WKB)
    et le maillage sont strictement identiques."""
    key = (hashlib.sha256(shapely.to_wkb(geometry, byte_order=1, include_srid=False)).digest(), dx, dy, nx, ny)
    with _mask_cache_lock:
        cached = _mask_cache.get(key)
        if cached is not None:
            _mask_cache.move_to_end(key)
            return cached.copy()
    gx, gy = _grid_coords(dx, dy, nx, ny)
    shapely.prepare(geometry)
    mask = shapely.contains_xy(geometry, gx, gy)
    with _mask_cache_lock:
        _mask_cache[key] = mask.copy()
        while len(_mask_cache) > _GRID_CACHE_SIZE:
            _mask_cache.popitem(last=False)
    return mask


def cut_lengths(geometry, dx, dy, nx, ny):
    """Longueur de contour par cellule (mm) ; les longs segments sont d'abord redécoupés au pas du raster."""
    xs, ys, ls = [], [], []
    for part in polygons(geometry):
        for ring in (part.exterior, *part.interiors):
            xy = shapely.get_coordinates(shapely.segmentize(ring, min(dx, dy)))
            seg = np.diff(xy, axis=0)
            xs.append((xy[:-1, 0] + xy[1:, 0]) / 2)
            ys.append((xy[:-1, 1] + xy[1:, 1]) / 2)
            ls.append(np.hypot(seg[:, 0], seg[:, 1]))
    grid = np.zeros((ny, nx))
    if xs:
        ix = np.clip((np.concatenate(xs) / dx).astype(int), 0, nx - 1)
        iy = np.clip((np.concatenate(ys) / dy).astype(int), 0, ny - 1)
        np.add.at(grid, (iy, ix), np.concatenate(ls))
    return grid


def window_sums(grid, size):
    """Somme sur toutes les fenêtres size × size entièrement dans le panneau."""
    ny, nx = grid.shape
    size_y, size_x = min(size, ny), min(size, nx)
    integral = np.zeros((ny + 1, nx + 1))
    integral[1:, 1:] = grid.cumsum(0).cumsum(1)
    return (integral[size_y:, size_x:] - integral[:-size_y, size_x:]
            - integral[size_y:, :-size_x] + integral[:-size_y, :-size_x]), size_x, size_y


def _edges(geometry):
    """Arêtes de tous les contours, en lignes (x1, y1, x2, y2)."""
    parts = polygons(geometry)
    if not parts:
        return np.empty((0, 4))
    xy, ring = shapely.get_coordinates(shapely.get_rings(parts), return_index=True)
    same = ring[:-1] == ring[1:]
    return np.hstack([xy[:-1][same], xy[1:][same]])


def _crossings(edges, step, count):
    """Métal coupé par les droites u = (k + 0.5) × step, k < count, exact le long de ces droites.

    `edges` porte (u1, v1, u2, v2). Renvoie (k, début, fin) pour chaque segment de métal."""
    u1, v1, u2, v2 = edges.T
    # Demi-ouvert, lo ≤ u < hi : un sommet sur la droite n'est compté qu'une fois.
    first = np.clip(np.ceil(np.minimum(u1, u2) / step - 0.5), 0, count).astype(int)
    stop = np.clip(np.ceil(np.maximum(u1, u2) / step - 0.5), 0, count).astype(int)
    n = stop - first
    edge = np.repeat(np.arange(len(n)), n)
    k = first[edge] + np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
    u = (k + 0.5) * step
    v = v1[edge] + (u - u1[edge]) * (v2[edge] - v1[edge]) / (u2[edge] - u1[edge])
    order = np.lexsort((v, k))
    k, v = k[order], v[order]
    # Une droite traverse les contours fermés un nombre pair de fois : le métal est entre deux passages.
    if np.any(k[0::2] != k[1::2]):
        raise ValueError("Contours non fermés : sections de métal non mesurables.")
    return k[0::2], v[0::2], v[1::2]


def sections(edges, span, depth, samples, min_run, step):
    """Métal traversé par `samples` sections régulières d'une portée, avec et sans critère de continuité.

    `edges` porte (u1, v1, u2, v2), la portée suivant u. Chaque section est mesurée
    exactement sur les contours. Une portion ne porte la flexion que si le métal y est
    continu dans le sens de la portée sur au moins `min_run` : cette continuité est
    lue sur des droites parallèles à la portée, espacées d'environ `step`, exactes
    le long de chaque droite. Renvoie (hauteur portante, hauteur de tout le métal)."""
    pitch = span / samples
    lines = max(1, math.ceil(depth / step))
    gap = depth / lines
    section, low, high = _crossings(edges, pitch, samples)
    row, start, end = _crossings(edges[:, [1, 0, 3, 2]], gap, lines)
    long = end - start >= min_run
    row, start, end = row[long], start[long], end[long]
    # carried[j, i] : la droite j est continue à travers la section i.
    first = np.clip(np.ceil(start / pitch - 0.5), 0, samples).astype(int)
    stop = np.clip(np.floor(end / pitch - 0.5) + 1, 0, samples).astype(int)
    marks = np.zeros((lines, samples + 1))
    np.add.at(marks, (row, first), 1)
    np.add.at(marks, (row, np.maximum(first, stop)), -1)
    carried = marks.cumsum(axis=1)[:, :samples] > 0
    below = np.vstack([np.zeros((1, samples)), carried.cumsum(axis=0)])
    j0 = np.clip(np.ceil(low / gap - 0.5), 0, lines).astype(int)
    j1 = np.clip(np.ceil(high / gap - 0.5), 0, lines).astype(int)
    crossed = j1 - j0
    kept = below[j1, section] - below[j0, section]
    # Segment plus mince que l'écart des droites : la droite la plus proche décide.
    nearest = np.clip(np.floor((low + high) / 2 / gap), 0, lines - 1).astype(int)
    share = np.where(crossed > 0, kept / np.maximum(crossed, 1), carried[nearest, section])
    length = high - low
    return (np.bincount(section, length * share, samples), np.bincount(section, length, samples))


def cantilevers(geometry, thickness_mm, force_N, yield_MPa, width_mm, below_mm, openings=None):
    """Parts thinner than `width_mm` held on one side only, with their root stress under `force_N` at the tip.

    The stress uses the width of the attachment, so a tapered tip is not judged by
    its narrow end. Parts thinner than `below_mm` are already reported as thin metal.
    Without a yield strength (`yield_MPa` None) the ratio is None. `openings` (geometry.Openings)
    shares an opening already computed, or being computed, by the analysis.
    """
    from .geometry import Openings, _length

    radius = width_mm / 2
    core = MultiPolygon((openings or Openings(geometry)).opened(radius))
    shapely.prepare(core)
    found = []
    for part in polygons(geometry.difference(core)):
        length = _length(part)
        if length < width_mm or part.area / length < 1:
            continue  # convex corners and arc slivers
        # A part farther than CONTACT_MM from the core has no contact: its polygonal buffer lies
        # inside the true one. Skips buffering a whole perforated panel when the core is empty.
        if not shapely.dwithin(part, core, CONTACT_MM):
            continue
        # A hole farther than twice CONTACT_MM from the core changes nothing the buffer brings into
        # it: filling such holes spares buffering a residue that still holds thousands of them.
        rings = list(part.interiors)
        if rings:
            kept = shapely.dwithin(shapely.polygons(rings), core, 2 * CONTACT_MM)
            part_near = Polygon(part.exterior, [ring for ring, keep in zip(rings, kept) if keep])
        else:
            part_near = part
        contacts = polygons(part_near.buffer(CONTACT_MM).intersection(core))
        if len(contacts) != 1:
            continue  # held on two sides: a bridge, not a cantilever
        root = _length(contacts[0]) - 2 * CONTACT_MM  # the contact strip overhangs by its width on each side
        if root < below_mm:
            continue
        stress = 6 * force_N * length / (root * thickness_mm ** 2)
        found.append({"position": part.representative_point().coords[0], "length_mm": length,
                      "root_width_mm": root, "stress_MPa": stress,
                      "yield_ratio": stress / yield_MPa if yield_MPa else None})
    return found


# Métal qui s'arrête juste avant l'appui : un liseré vide de quelques pixels au bord d'une image, ou un dessin
# un peu plus étroit que la tôle. La flexion y est presque nulle (moins de 8 % du maximum à 2 % de la portée) :
# ces sections ne décident pas de la tenue, elles posent une question de fixation (constat EDGE_GAP).
# Repères provisoires.
EDGE_GAP_MAX_MM = 15.0
EDGE_GAP_FRACTION = 0.02


def edge_gaps(metal_mm, span_mm):
    """Nombre de sections sans métal porteur à chaque bout de la portée ; 0 si le vide dépasse la tolérance."""
    n = len(metal_mm)
    carried = np.flatnonzero(metal_mm > 0)
    if not carried.size:
        return 0, 0
    limit = min(EDGE_GAP_MAX_MM, EDGE_GAP_FRACTION * span_mm) * n / span_mm
    return tuple(gap if gap <= limit else 0 for gap in (int(carried[0]), int(n - 1 - carried[-1])))


def beam(metal_height_mm, span_mm, loaded_width_mm, thickness_mm, pressure_MPa, E_MPa, *, ends=(True, True)):
    """Flèche à mi-portée et contrainte maximale d'une poutre à inertie variable.

    metal_height_mm[i] : métal traversé par la section i (sections régulières sur la portée).
    `ends` : bouts de la portée où un vide étroit (`edge_gaps`) est écarté du calcul. La portée et la
    charge restent entières : le résultat est du côté prudent.
    """
    n = len(metal_height_mm)
    first, last = (gap if allowed else 0 for gap, allowed in zip(edge_gaps(metal_height_mm, span_mm), ends))
    x = ((np.arange(n) + 0.5) * span_mm / n)[first:n - last]
    metal_height_mm = metal_height_mm[first:n - last]
    q = pressure_MPa * loaded_width_mm  # N/mm le long de la portée
    moment = q * x * (span_mm - x) / 2
    unit = np.where(x <= span_mm / 2, x, span_mm - x) / 2
    inertia = thickness_mm ** 3 / 12 * metal_height_mm
    if np.any(inertia <= 0):
        return math.inf, math.inf, float(x[int(np.argmin(metal_height_mm))])
    deflection = float(np.sum(moment * unit / (E_MPa * inertia)) * span_mm / n)
    stress = moment * 6 / (thickness_mm ** 2 * metal_height_mm)
    worst = int(np.argmax(stress))
    return deflection, float(stress[worst]), float(x[worst])


def ground_cantilever(metal_width_mm, height_mm, embedment_mm, loaded_width_mm, thickness_mm, pressure_MPa, E_MPa):
    """Console encastrée au sol : flèche en tête et contrainte maximale au-dessus du sol.

    metal_width_mm[i] : métal traversé par la section i, sections régulières de y = 0 (tête,
    l'axe des y descend comme dans le SVG) à y = height_mm (pied). Le vent ne charge que la
    partie hors sol ; la partie enterrée est tenue par le sol, supposé indéformable."""
    n = len(metal_width_mm)
    y = (np.arange(n) + 0.5) * height_mm / n
    # Un vide étroit en tête, au bout libre, ne porte rien et n'a rien à porter.
    above = (y < height_mm - embedment_mm) & (np.arange(n) >= edge_gaps(metal_width_mm, height_mm)[0])
    q = pressure_MPa * loaded_width_mm  # N/mm le long de la hauteur
    moment = q * y[above] ** 2 / 2
    metal = metal_width_mm[above]
    if not metal.size or np.any(metal <= 0):
        return math.inf, math.inf, float(y[above][int(np.argmin(metal))]) if metal.size else 0.0
    inertia = thickness_mm ** 3 / 12 * metal
    deflection = float(np.sum(moment * y[above] / (E_MPa * inertia)) * height_mm / n)
    stress = moment * 6 / (thickness_mm ** 2 * metal)
    worst = int(np.argmax(stress))
    return deflection, float(stress[worst]), float(y[above][worst])


def stiffened_beam(metal_width_mm, height_mm, count, loaded_width_mm, thickness_mm, pressure_MPa, E_MPa):
    """Pire sous-panneau vertical entre traverses horizontales régulièrement espacées.

    `count` traverses découpent la hauteur en `count + 1` sous-portées de hauteur
    `height_mm / (count + 1)`, en supposant une liaison sans jeu entre la tôle et les traverses."""
    bands = count + 1
    sub_span = height_mm / bands
    chunks = np.array_split(metal_width_mm, bands)
    worst_deflection = 0.0
    worst_stress = -1.0
    worst_y = 0.0
    for idx, chunk in enumerate(chunks):
        # Un vide au droit d'une traverse coupe la tôle : seuls les bouts du panneau sont tolérés.
        d, s, y_local = beam(chunk, sub_span, loaded_width_mm, thickness_mm, pressure_MPa, E_MPa,
                             ends=(idx == 0, idx == bands - 1))
        y_global = idx * sub_span + y_local
        if not math.isfinite(s):
            return math.inf, math.inf, y_global
        if d > worst_deflection:
            worst_deflection = d
        if s > worst_stress:
            worst_stress = s
            worst_y = y_global
    return worst_deflection, worst_stress, worst_y


# Traverse : poutre sur deux appuis entre ses fixations, chargée par la bande de tôle qu'elle
# reprend. 1,25 est la réaction de l'appui central d'une tôle continue sur deux travées, la plus
# forte des cas à 1, 2 ou 3 traverses ; 235 MPa est l'acier de construction courant (S235), valeur
# provisoire tant que la nuance du profilé n'est pas déclarée.
STIFFENER_REACTION = 1.25
STIFFENER_YIELD_MPA = 235.0


def stiffener_inertia(section):
    """Inertie de flexion (mm⁴) sous le vent, autour de l'axe du plan de la tôle."""
    depth, breadth = section["depth_mm"], section["breadth_mm"]
    full = breadth * depth**3 / 12
    if section["shape"] == "flat":
        return full
    wall = section["wall_mm"]
    return full - (breadth - 2 * wall) * (depth - 2 * wall) ** 3 / 12


def stiffener_check(section, span_mm, tributary_mm, pressure_MPa, gamma, E_MPa, deflection_ratio):
    """La traverse porte-t-elle elle-même le vent ? Sans section déclarée, rien n'est vérifié.

    `effective` : contrainte sous la pression de calcul dans la limite du profilé, et flèche de
    service dans la flèche admissible du site. Une traverse qui ne l'est pas ne compte pas comme appui."""
    if section is None:
        return {"status": "unverified", "effective": False}
    inertia = stiffener_inertia(section)
    line_load = pressure_MPa * tributary_mm * STIFFENER_REACTION  # N/mm, pression de calcul
    stress = line_load * span_mm**2 / 8 * (section["depth_mm"] / 2) / inertia
    deflection = 5 * (line_load / gamma) * span_mm**4 / (384 * E_MPa * inertia)
    limit = span_mm / deflection_ratio
    effective = stress <= STIFFENER_YIELD_MPA and deflection <= limit
    return {"status": "verified" if effective else "insufficient", "effective": effective,
            "span_mm": span_mm, "tributary_mm": tributary_mm, "inertia_mm4": inertia,
            "line_load_N_per_mm": line_load, "max_stress_MPa": stress, "yield_MPa": STIFFENER_YIELD_MPA,
            "deflection_mm": deflection, "deflection_limit_mm": limit, "reaction_factor": STIFFENER_REACTION}


def governing(kind, supports):
    """Cas de poutre qui juge la pose déclarée.

    Sur quatre bords ou avec traverses horizontales, la plaque est au moins aussi raide que la
    meilleure des poutres disponibles : la plus faible contrainte reste une borne prudente."""
    # Une traverse non vérifiée ou insuffisante ne soulage pas la tôle : son cas reste publié, sans juger.
    stiffened = supports.get("horizontal_stiffeners", {}).get("stiffener", {}).get("effective", False)
    if not stiffened:
        supports = {key: case for key, case in supports.items() if key != "horizontal_stiffeners"}
    if kind == "ground_stakes":
        return "ground"
    if kind == "top_bottom_rails":
        return "horizontal_stiffeners" if "horizontal_stiffeners" in supports else "horizontal_edges"
    if kind == "four_edges":
        stresses = {key: case["max_stress_MPa"] for key, case in supports.items()}
        if any(value is not None for value in stresses.values()):
            return min((key for key in stresses if stresses[key] is not None), key=lambda key: stresses[key])
        return "vertical_edges"
    if "horizontal_stiffeners" in supports:
        stresses = {
            key: supports[key]["max_stress_MPa"]
            for key in ("vertical_edges", "horizontal_stiffeners")
            if key in supports
        }
        if any(value is not None for value in stresses.values()):
            return min((key for key in stresses if stresses[key] is not None), key=lambda key: stresses[key])
    return "vertical_edges"


def bracket_force(site, width_mm, height_mm, design_pressure_kN_m2):
    """Effort moyen par patte de fixation (N) : pression de calcul sur la surface brute, coefficient
    de pression déjà réduit pour une paroi ajourée."""
    if site["supports"] != "posts_with_brackets":
        return None
    return design_pressure_kN_m2 * 1e-3 * width_mm * height_mm / (2 * site["brackets_per_edge"])


# Paroi ajourée (EN 1991-1-4 §7.4.3) : sous 80 % de plein, elle se calcule comme un treillis
# plan (§7.11), dont l'effort s'applique à la seule surface de métal. 2,0 majore le coefficient
# de force des treillis à barres plates aux taux de plein d'un brise-vue ; valeur provisoire.
SOLID_WALL_SOLIDITY = 0.8
LATTICE_FORCE_COEFFICIENT = 2.0


def pressure_coefficient(cp_net, solidity):
    """Coefficient appliqué à la surface brute du panneau, et la règle qui l'a donné."""
    if solidity >= SOLID_WALL_SOLIDITY:
        return cp_net, "solid_wall"
    lattice = LATTICE_FORCE_COEFFICIENT * solidity
    return (cp_net, "solid_wall") if lattice >= cp_net else (lattice, "porous_lattice")


class Bending(NamedTuple):
    """Cas de poutre d'un panneau sous le vent de calcul, et celui qui juge la pose déclarée."""

    supports: dict
    governing: str
    metal_mm: np.ndarray  # métal porteur des sections du cas qui juge
    solidity: float
    coefficient: float
    coefficient_rule: str
    design_pressure_kN_m2: float


def bending(geometry, settings, site, o):
    """Flexion sous le vent selon chaque pose ; `site` est résolu, `o` complète DEFAULTS."""
    width, height, t = settings.panel_width_mm, settings.panel_height_mm, settings.thickness_mm
    yield_MPa = o["yield_MPa"]
    # Contrainte sous la pression de calcul (ELU) ; la flèche, sans γ, se lit à l'état de service.
    gamma = site["load_factor"]
    solidity = geometry.area / (width * height)
    cp, cp_rule = pressure_coefficient(site["cp_net"], solidity)
    design_pressure = o["wind_pressure_kN_m2"] * cp * gamma
    pressure = design_pressure * 1e-3  # kN/m² → N/mm²
    # Borne prudente : seul le métal continu dans le sens de la portée porte la flexion.
    # La borne haute (tout le métal de la section) reste publiée pour comparaison.
    edges, n = _edges(geometry), int(o["section_samples"])
    along_x, all_x = sections(edges, width, height, n, width * o["load_path_fraction"], o["continuity_step_mm"])
    along_y, all_y = sections(edges[:, [1, 0, 3, 2]], height, width, n, height * o["load_path_fraction"],
                              o["continuity_step_mm"])
    posts = beam(along_x, width, height, t, pressure, o["E_MPa"])
    rails = beam(along_y, height, width, t, pressure, o["E_MPa"])
    posts_all = beam(all_x, width, height, t, pressure, o["E_MPa"])
    rails_all = beam(all_y, height, width, t, pressure, o["E_MPa"])
    def case(label, span, result, upper):
        # Une section sans métal porteur ne porte rien : flèche et contrainte non bornées (None en JSON).
        deflection, stress, critical = result
        finite = math.isfinite(deflection)
        return {"label": label, "span_mm": span, "deflection_mm": deflection / gamma if finite else None,
                "deflection_limit_mm": span / o["deflection_ratio"],
                "max_stress_MPa": stress if finite else None, "critical_mm": critical,
                "yield_ratio": stress / yield_MPa if finite and yield_MPa else None,
                "all_metal_max_stress_MPa": upper[1] if math.isfinite(upper[1]) else None}

    supports = {"vertical_edges": case("deux bords verticaux (poteaux)", width, posts, posts_all),
                "horizontal_edges": case("bords haut et bas (rails)", height, rails, rails_all)}
    stiff = site.get("horizontal_stiffeners")
    if stiff:
        sub_span = height / (stiff["count"] + 1)
        along_ys, all_ys = sections(
            edges[:, [1, 0, 3, 2]], height, width, n, sub_span * o["load_path_fraction"], o["continuity_step_mm"]
        )
        stiff_res = stiffened_beam(along_ys, height, stiff["count"], width, t, pressure, o["E_MPa"])
        stiff_all = stiffened_beam(all_ys, height, stiff["count"], width, t, pressure, o["E_MPa"])
        noun = "traverse horizontale" if stiff["count"] == 1 else "traverses horizontales"
        supports["horizontal_stiffeners"] = {
            **case(
                f"{stiff['count']} {noun} ({stiff['profile']}, sous-portée {sub_span:.0f} mm, provisoire)",
                sub_span,
                stiff_res,
                stiff_all,
            ),
            # The traverse spans the panel width between its fixings and takes one sub-span of sheet.
            "stiffener": stiffener_check(stiff.get("section"), width, sub_span, pressure, gamma, o["E_MPa"],
                                         o["deflection_ratio"]),
        }
    if site["supports"] == "ground_stakes":
        # Console de la hauteur hors sol ; la flèche admissible d'une console se lit sur deux fois sa longueur.
        free = height - site["embedment_mm"]
        planted = ground_cantilever(along_y, height, site["embedment_mm"], width, t, pressure, o["E_MPa"])
        planted_all = ground_cantilever(all_y, height, site["embedment_mm"], width, t, pressure, o["E_MPa"])
        supports["ground"] = {**case("pied planté au sol (console)", free, planted, planted_all),
                              "deflection_limit_mm": 2 * free / o["deflection_ratio"]}
    governing_key = governing(site["supports"], supports)
    metal = {"vertical_edges": along_x, "horizontal_stiffeners": along_ys if stiff else None}.get(governing_key, along_y)
    return Bending(supports, governing_key, metal, solidity, cp, cp_rule, design_pressure)


def governing_stresses(pieces, settings, site=None, E_MPa=None):
    """Contrainte (MPa) du cas qui juge la pose, pour chaque panneau ; None si une section ne porte rien."""
    site = site if site is not None and "origins" in site else resolve_site(site)
    o = {**DEFAULTS, "wind_pressure_kN_m2": site["wind_pressure_kN_m2"], "deflection_ratio": site["deflection_ratio"]}
    if E_MPa is not None:
        o["E_MPa"] = E_MPa
    cases = (bending(piece, settings, site, o) for piece in pieces)
    return [case.supports[case.governing]["max_stress_MPa"] for case in cases]


def flatness(geometry, settings, options=None, thin_metal_mm=0.0, material=None, site=None, cut_density=None,
             openings=None, open_area=None, handling=None, corner_placement=None):
    """Indicateurs et constats ; `options` remplace des valeurs de DEFAULTS.

    `thin_metal_mm` : largeur sous laquelle une partie est déjà signalée comme métal fin.
    `material` : matière du projet (Material ou son dictionnaire). Son module, sa densité et
    sa limite élastique remplacent les défauts provisoires ; sans limite élastique, la
    contrainte reste publiée mais n'est comparée à rien.
    `site` : bloc « Site et pose » du projet, brut ou résolu ; sinon ses défauts provisoires
    (vent 0,6 kN/m², cp_net 1,3, γ 1,5, deux poteaux, L/100).
    `cut_density` : densité de coupe maximale du profil atelier ({"value", "source", "status"}),
    qui remplace le repère provisoire par mm d'épaisseur quand elle est déclarée.
    `openings` : ouvertures morphologiques de `geometry` déjà engagées par l'analyse (geometry.Openings).
    `open_area`, `handling` : ajour global maximal (%) et masse par personne (kg) du profil atelier
    ({"value", "source", "status"}), qui remplacent les repères provisoires quand ils sont déclarés.
    `corner_placement` : contraintes relevées autour des coins d'une photo redressée (corner_placement.measure)."""
    site = site if site is not None and "origins" in site else resolve_site(site)
    # Sans partie hors sol, la console aurait une portée nulle ou négative : refusé plutôt que publié.
    check_embedment(site, settings.panel_height_mm)
    o = {**DEFAULTS, "wind_pressure_kN_m2": site["wind_pressure_kN_m2"],
         "deflection_ratio": site["deflection_ratio"], **(options or {})}
    if open_area:
        o["max_open_percent"] = open_area["value"]
    if handling:
        o["handling_kg"] = handling["value"]
    width, height, t = settings.panel_width_mm, settings.panel_height_mm, settings.thickness_mm
    density_kg_m3 = settings.density_kg_m3
    if material is not None:
        material = material if isinstance(material, Material) else strict(Material, material)
        o["E_MPa"], o["yield_MPa"], density_kg_m3 = material.E_MPa, material.yield_strength_MPa, material.density_kg_m3
        yield_source = "project_material" if material.yield_strength_MPa is not None else "missing_from_project_material"
    else:
        yield_source = "provisional_default"
    yield_MPa = o["yield_MPa"]
    yield_text = material.yield_strength_source if yield_source == "project_material" else YIELD_SOURCES[yield_source]
    if openings is None:
        from .geometry import Openings
        # The cantilever opening runs in a thread while the raster and sections are measured.
        openings = Openings(geometry)
        openings.prefetch(o["cantilever_width_mm"] / 2)
    dx, dy, nx, ny = _grid(width, height, o["window_mm"])
    mask = metal_mask(geometry, dx, dy, nx, ny)
    size = max(1, round(o["window_mm"] / max(dx, dy)))

    metal_cells, sx, sy = window_sums(mask.astype(float), size)
    window_area = sx * sy
    open_local = 100 * (1 - metal_cells / window_area)
    iy, ix = np.unravel_index(int(np.argmax(open_local)), open_local.shape)
    open_at = ((ix + sx / 2) * dx, (iy + sy / 2) * dy)

    density_size = (max(1,round(cut_density["window_mm"]/max(dx,dy))) if cut_density and cut_density.get("window_mm") else size)
    lengths = cut_lengths(geometry, dx, dy, nx, ny)
    cuts, cut_sx, cut_sy = window_sums(lengths, density_size)
    density = cuts / (cut_sx * cut_sy * dx * dy) * 1000  # mm/mm² → m/m²
    jy, jx = np.unravel_index(int(np.argmax(density)), density.shape)
    density_at = ((jx + cut_sx / 2) * dx, (jy + cut_sy / 2) * dy)
    declared_density = cut_density is not None and cut_density.get("value") is not None
    density_limit = cut_density["value"] if declared_density else o["cut_density_m_per_m2_per_mm"] * t

    gamma, stiff = site["load_factor"], site.get("horizontal_stiffeners")
    case = bending(geometry, settings, site, o)
    supports, governing_key, solidity = case.supports, case.governing, case.solidity
    cp, cp_rule, design_pressure = case.coefficient, case.coefficient_rule, case.design_pressure_kN_m2
    open_percent = 100 * (1 - solidity)
    held = cantilevers(geometry, t, o["hand_force_N"], yield_MPa, o["cantilever_width_mm"], thin_metal_mm, openings)
    mass = geometry.area * t * density_kg_m3 * 1e-9
    source = {"rule_source": "default", "rule_status": "provisional"}
    density_source = ({"rule_source": cut_density["source"], "rule_status": cut_density["status"]}
                      if declared_density else source)
    # Matière d'essai (qualification « experimental ») : sa limite élastique reste provisoire.
    strength = {"rule_source": "project_material" if yield_source == "project_material" else "default",
                "rule_status": "provisional", "yield_source": yield_source}
    findings = []
    if (yield_source == "project_material"
            and not material.yield_thickness_min_mm <= t <= material.yield_thickness_max_mm):
        findings.append(finding("MATERIAL_THICKNESS_OUTSIDE_SOURCE", "warning",
            "Épaisseur du projet hors de la plage où la limite élastique de la matière est donnée.",
            thickness_mm=t, minimum_mm=material.yield_thickness_min_mm, maximum_mm=material.yield_thickness_max_mm,
            yield_strength_source=yield_text, rule_source="project_material", rule_status="provisional"))
    if density.max() > density_limit:
        findings.append(finding("CUT_DENSITY", "warning",
            "Découpes très denses pour cette épaisseur : risque de voile thermique à la découpe.",
            density_at, cut_density_m_per_m2=float(density.max()), window_mm=density_size * max(dx, dy),
            window_width_mm=cut_sx * dx, window_height_mm=cut_sy * dy, threshold_m_per_m2=density_limit,
            **{k: cut_density[k] for k in ("rule_reference", "rule_date") if cut_density and cut_density.get(k)}, **density_source))
    if cut_density and cut_density.get("window_mm") and density.max() > density_limit:
        from scipy.ndimage import label, maximum_position
        areas, count = label(density > density_limit, structure=np.ones((3,3)))
        if count > 1:
            peaks = maximum_position(density, areas, list(range(1,count+1)))
            for py, px in sorted(peaks, key=lambda point: -density[point])[:32]:
                if areas[py,px] == areas[jy,jx]:
                    continue
                findings.append(finding("CUT_DENSITY","warning","Autre zone dépassant la densité de coupe déclarée.",
                    ((px+cut_sx/2)*dx,(py+cut_sy/2)*dy), cut_density_m_per_m2=float(density[py,px]),
                    window_mm=density_size*max(dx,dy), window_width_mm=cut_sx*dx, window_height_mm=cut_sy*dy,
                    threshold_m_per_m2=density_limit,
                    **{k:cut_density[k] for k in ("rule_reference","rule_date") if cut_density.get(k)},**density_source))
    if open_percent > o["max_open_percent"]:
        open_source = {"rule_source": open_area["source"], "rule_status": open_area["status"]} if open_area else source
        findings.append(finding("OPEN_AREA", "warning",
            (f"Panneau ajouré au-delà de l'ajour global de l'atelier ({o['max_open_percent']:g} %)" if open_area
             else "Panneau ajouré à plus de la moitié")
            + " : la tôle risque nettement plus de se voiler à la découpe. Le repère indique la zone la plus ouverte.",
            open_at, open_area_percent=open_percent, threshold_percent=o["max_open_percent"], **open_source))
    # Seuls les appuis déclarés pour la pose produisent un constat ; l'autre cas et la flèche
    # (poutre sans effet de membrane, très prudente pour une tôle mince) restent des indicateurs. Dépasser la limite élastique, c'est garder une déformation après la
    # rafale : le panneau reste plié. Une section sans métal porteur n'est pas une flexion : rien
    # n'y passe d'un appui à l'autre, quelle que soit la limite élastique.
    held_case = supports[governing_key]
    critical_at = ((held_case["critical_mm"], height / 2) if governing_key == "vertical_edges"
                   else (width / 2, held_case["critical_mm"]))  # rails and ground: along the height
    load = dict(wind_pressure_kN_m2=o["wind_pressure_kN_m2"], cp_net=site["cp_net"], load_factor=gamma,
                pressure_coefficient=cp, pressure_coefficient_rule=cp_rule, solidity=solidity,
                design_pressure_kN_m2=design_pressure, supports=site["supports"],
                **({"horizontal_stiffeners": dict(stiff)} if stiff else {}))
    if held_case["max_stress_MPa"] is None:
        findings.append(finding("NO_LOAD_PATH", "warning",
            "Une bande du panneau ne contient aucun métal continu : rien ne porte le vent jusqu'aux appuis "
            f"({SUPPORTS[site['supports']]}). Relier le métal à cet endroit ; au bord d'une image, la recadrer "
            "au ras du métal.",
            critical_at, **load, **strength))
    elif governing_key != "ground":
        # Même mesure que la poutre : bouts vides écartés du calcul, donc à fixer autrement.
        if governing_key == "vertical_edges":
            span, sides = width, (("left", "gauche"), ("right", "droit"))
        else:
            span, sides = height, (("top", "haut"), ("bottom", "bas"))
        gaps = [(gap * span / len(case.metal_mm), *side)
                for side, gap in zip(sides, edge_gaps(case.metal_mm, span)) if gap]
        if gaps:
            gap, worst, _ = max(gaps)
            at = span if worst in ("right", "bottom") else 0.0
            findings.append(finding("EDGE_GAP", "warning",
                f"Le métal continu s'arrête à environ {gap:.0f} mm du bord "
                + " et du bord ".join(name for _, _, name in gaps)
                + " : à cet endroit, rien n'atteint l'appui. Fermer le bord, ou recadrer l'image au ras du métal.",
                (at, height / 2) if governing_key == "vertical_edges" else (width / 2, at),
                gap_mm=gap, edges=[side for _, side, _ in gaps],
                threshold_mm=min(EDGE_GAP_MAX_MM, EDGE_GAP_FRACTION * span), supports=site["supports"], **source))
    if (held_case["yield_ratio"] or 0) > 1:
        findings.append(finding("WIND_YIELD", "warning",
            f"Sous le vent de calcul (vent × coefficient de pression × γ, valeurs provisoires sauf déclaration du site), "
            f"{SUPPORTS[site['supports']]}, la flexion dépasse la limite élastique : "
            "le panneau resterait déformé. Réduire l'ajour de cette bande, épaissir ou ajouter des appuis.",
            critical_at, max_stress_MPa=held_case["max_stress_MPa"],
            yield_MPa=yield_MPa, deflection_mm=held_case["deflection_mm"], **load, **strength))
    placed = None
    if corner_placement:
        from .corner_placement import spread
        placed = spread(corner_placement, held_case["max_stress_MPa"], yield_MPa)
    if placed and placed["decides"]:
        # Le dessin lu tient ou ne tient pas selon le placement : ni l'un ni l'autre n'est établi.
        low, high = placed["yield_ratio"] or (None, None)
        extent = (f" : de {100 * low:.0f} à {100 * high:.0f} % de la limite élastique" if high is not None
                  else " : certains placements laissent une bande sans métal continu")
        findings.append(finding("CORNER_PLACEMENT", "warning",
            f"La tenue au vent dépend du placement des coins de la photo redressée, à 0,1 % près{extent}. "
            "Garder une marge (tôle plus épaisse, motif plus plein, appuis plus proches) ou partir d'une photo plus grande.",
            critical_at, stress_range_MPa=placed["stress_MPa"], yield_MPa=yield_MPa, step_percent=placed["step_percent"],
            **strength))
    if stiff:
        checked = supports["horizontal_stiffeners"]["stiffener"]
        if checked["status"] == "unverified":
            findings.append(finding("STIFFENER_UNVERIFIED", "warning",
                "Traverse déclarée sans section : elle n'est pas comptée comme appui. "
                "Renseigner sa section (tube ou plat) pour la vérifier.",
                (width / 2, height / 2), profile=stiff["profile"], **source))
        elif checked["status"] == "insufficient":
            findings.append(finding("STIFFENER_INSUFFICIENT", "warning",
                "La traverse fléchit ou travaille trop sous le vent de calcul pour servir d'appui : "
                "elle n'est pas comptée. Choisir une section plus forte ou rapprocher ses fixations.",
                (width / 2, height / 2), profile=stiff["profile"],
                **{key: checked[key] for key in ("span_mm", "max_stress_MPa", "yield_MPa", "deflection_mm",
                                                 "deflection_limit_mm")}, **source))
    for item in held:
        if (item["yield_ratio"] or 0) > 1:
            findings.append(finding("CANTILEVER", "warning",
                "Partie tenue d'un seul côté : une poussée de la main en bout la plierait. "
                "Élargir sa base, la raccourcir ou la relier au reste de la pièce.",
                item["position"], length_mm=item["length_mm"], root_width_mm=item["root_width_mm"],
                stress_MPa=item["stress_MPa"], force_N=o["hand_force_N"], yield_MPa=yield_MPa, **strength))
    metrics = {
        "window_mm": size * max(dx, dy),
        "raster_step_mm": max(dx, dy),
        "section_samples": len(case.metal_mm),
        "open_percent": open_percent,
        "max_open_percent": o["max_open_percent"],
        "max_local_open_percent": float(open_local.max()),
        "max_local_open_at_mm": [float(v) for v in open_at],
        "cut_density_m_per_m2": float(geometry.boundary.length / (width * height) * 1000),
        "max_local_cut_density_m_per_m2": float(density.max()),
        "max_local_cut_density_at_mm": [float(v) for v in density_at],
        "cut_density_limit_m_per_m2": density_limit,
        "cut_density_source": density_source["rule_source"],
        "wind_pressure_kN_m2": o["wind_pressure_kN_m2"],
        "cp_net": site["cp_net"],
        "solidity": solidity,
        "pressure_coefficient": cp,
        "pressure_coefficient_rule": cp_rule,
        "load_factor": gamma,
        "design_pressure_kN_m2": design_pressure,
        "site_supports": site["supports"],
        "brackets_per_edge": site["brackets_per_edge"],
        **({"horizontal_stiffeners": dict(stiff)} if stiff else {}),
        "governing_support": governing_key,
        "site_origins": dict(site["origins"]),
        "site_text": describe_site(site),
        "bracket_force_N": bracket_force(site, width, height, design_pressure),
        "deflection_ratio": o["deflection_ratio"],
        "yield_MPa": yield_MPa,
        "yield_source": yield_source,
        "yield_source_text": yield_text,
        "E_MPa": o["E_MPa"],
        "density_kg_m3": density_kg_m3,
        "material_name": material.name if material is not None else None,
        "safety_factor": gamma,
        "supports": supports,
        "load_path_min_mm": width * o["load_path_fraction"],
        "cantilevers": len(held),
        "max_cantilever_yield_ratio": max((item["yield_ratio"] for item in held if item["yield_ratio"] is not None),
                                          default=None),
        "hand_force_N": o["hand_force_N"],
        "mass_kg": mass,
        "handling": "two_people" if mass > o["handling_kg"] else "one_person",
        "handling_limit_kg": o["handling_kg"],
        **({"corner_placement": placed} if placed else {}),
        **({"open_percent_source": open_area["source"], "open_percent_status": open_area["status"]} if open_area else {}),
        **({"handling_source": handling["source"], "handling_status": handling["status"]} if handling else {}),
    }
    return metrics, findings
