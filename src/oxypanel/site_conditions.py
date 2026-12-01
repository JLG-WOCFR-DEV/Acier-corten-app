"""Site and mounting of a project: wind, pressure coefficient, load factor, supports, deflection.

Every default is provisional, cited as such, until a site study or Oxymax confirms it.
The stiffness indicators (flatness.py) read the resolved values and cite their source.
"""

import math

from .model import InputError

SUPPORTS = {
    "two_posts": "deux poteaux (bords verticaux)",
    "top_bottom_rails": "rails haut et bas (bords horizontaux)",
    "four_edges": "cadre sur les quatre bords",
    "posts_with_brackets": "poteaux avec pattes de fixation",
    "ground_stakes": "planté au sol (pied encastré)",
}
# Profondeur plantée d'un panneau à piques, mesurée depuis son bord bas ; seulement pour
# « ground_stakes », où elle est requise. 200 mm : pique des panneaux à planter du commerce.
EMBEDMENT_BOUNDS = (50.0, 1000.0)
DEFAULT_EMBEDMENT_MM = 200.0
# Traverses horizontales (raidisseurs) fixées sur les poteaux ou le cadre ; présentes
# seulement quand le projet en déclare (1 à 3). Hors panneau planté au sol.
STIFFENER_COUNT_BOUNDS = (1, 3)
DEFAULT_STIFFENER_PROFILE = "Tube carré 40 × 40 × 3 mm"
# Section de la traverse, pour vérifier qu'elle porte elle-même le vent avant de la compter comme
# appui. `depth_mm` se mesure perpendiculairement à la tôle (sens du vent), `breadth_mm` dans le
# plan de la tôle ; `wall_mm` est l'épaisseur de paroi d'un tube. Sans section, la traverse reste
# un texte : elle est dessinée et citée, mais ne compte pas comme appui.
STIFFENER_SHAPES = ("tube", "flat")
STIFFENER_SECTION_BOUNDS = (1.0, 500.0)
DEFAULT_STIFFENER_SECTION = {"shape": "tube", "depth_mm": 40.0, "breadth_mm": 40.0, "wall_mm": 3.0}
# Valeurs provisoires, à confirmer pour chaque site :
# - vent de référence 0,6 kN/m² : ordre de grandeur d'une pression de pointe en jardin peu exposé ;
# - cp_net 1,3 : mur isolé plein, EN 1991-1-4 §7.4.1, valeur moyenne des zones, à confirmer ;
# - γ 1,5 : coefficient de charge variable à l'état limite ultime (EN 1990) ;
# - flèche admissible L/100 sous le vent sans coefficient de charge.
DEFAULTS = {
    "wind_pressure_kN_m2": 0.6,
    "cp_net": 1.3,
    "load_factor": 1.5,
    "supports": "two_posts",
    "brackets_per_edge": None,
    "deflection_ratio": 100.0,
    "source": "",
}
SOURCES = {
    "wind_pressure_kN_m2": "vent de référence provisoire, à établir pour le site",
    "cp_net": "mur isolé plein, EN 1991-1-4 §7.4.1, à confirmer",
    "load_factor": "coefficient de charge provisoire (EN 1990, action variable)",
    "supports": "appuis supposés, à confirmer à la pose",
    "deflection_ratio": "flèche admissible provisoire L/100",
}
KEYS = set(DEFAULTS) | {"schema_version"}
BOUNDS = {
    "wind_pressure_kN_m2": (0.05, 5.0),
    "cp_net": (0.1, 4.0),
    "load_factor": (1.0, 3.0),
    "deflection_ratio": (20.0, 1000.0),
}


def _number(value, key):
    low, high = BOUNDS[key]
    try:
        valid = type(value) in (int, float) and math.isfinite(value) and low <= value <= high
    except OverflowError:
        valid = False
    if not valid:
        raise InputError(f"Site et pose : {key} entre {low:g} et {high:g} requis", code="schema")
    return float(value)


def validate(site):
    """Bloc `site` d'un projet, complet et borné. `embedment_mm` n'existe que pour un panneau planté."""
    if (not isinstance(site, dict) or set(site) - {"embedment_mm", "horizontal_stiffeners"} != KEYS
            or ("embedment_mm" in site) != (site.get("supports") == "ground_stakes") or site["schema_version"] != 1):
        raise InputError("Site et pose : bloc incomplet ou inconnu", code="schema")
    result = {"schema_version": 1, **{key: _number(site[key], key) for key in BOUNDS}}
    if site["supports"] not in SUPPORTS:
        raise InputError("Site et pose : appuis inconnus", code="schema")
    brackets = site["brackets_per_edge"]
    if site["supports"] == "posts_with_brackets":
        if type(brackets) is not int or not 2 <= brackets <= 12:
            raise InputError("Site et pose : 2 à 12 pattes par bord requises", code="schema")
    elif brackets is not None:
        raise InputError("Site et pose : nombre de pattes réservé aux poteaux avec pattes", code="schema")
    source = site["source"]
    if not isinstance(source, str) or len(source) > 1000 or any(ord(c) < 32 and c not in "\n\t" for c in source):
        raise InputError("Site et pose : source, au plus 1 000 caractères", code="schema")
    planted = {}
    if site["supports"] == "ground_stakes":
        low, high = EMBEDMENT_BOUNDS
        depth = site["embedment_mm"]
        try:
            valid = type(depth) in (int, float) and math.isfinite(depth) and low <= depth <= high
        except OverflowError:
            valid = False
        if not valid:
            raise InputError(f"Site et pose : profondeur plantée entre {low:g} et {high:g} mm requise", code="schema")
        planted = {"embedment_mm": float(depth)}
    stiffeners = {}
    if "horizontal_stiffeners" in site:
        if site["supports"] == "ground_stakes":
            raise InputError(
                "Site et pose : traverses horizontales non prévues sur un panneau planté au sol",
                code="schema",
            )
        raw = site["horizontal_stiffeners"]
        if not isinstance(raw, dict) or set(raw) - {"section"} != {"count", "profile"}:
            raise InputError("Site et pose : traverses horizontales incomplètes", code="schema")
        count = raw["count"]
        low_count, high_count = STIFFENER_COUNT_BOUNDS
        if type(count) is not int or not low_count <= count <= high_count:
            raise InputError(
                f"Site et pose : {low_count} à {high_count} traverses horizontales requises",
                code="schema",
            )
        profile = raw["profile"]
        if (
            not isinstance(profile, str)
            or not profile.strip()
            or len(profile.strip()) > 120
            or any(ord(c) < 32 for c in profile)
        ):
            raise InputError(
                "Site et pose : profil de traverse requis (1 à 120 caractères)",
                code="schema",
            )
        stiffeners = {"horizontal_stiffeners": {"count": count, "profile": profile.strip(),
                                                **({"section": stiffener_section(raw["section"])}
                                                   if "section" in raw else {})}}
    return {**result, "supports": site["supports"], "brackets_per_edge": brackets, **planted, **stiffeners,
            "source": source.strip()}


def stiffener_section(section):
    """Section de traverse validée : tube (profondeur, largeur, paroi) ou plat (profondeur, largeur)."""
    shape = section.get("shape") if isinstance(section, dict) else None
    keys = {"shape", "depth_mm", "breadth_mm"} | ({"wall_mm"} if shape == "tube" else set())
    if shape not in STIFFENER_SHAPES or set(section) != keys:
        raise InputError("Site et pose : section de traverse incomplète ou inconnue", code="schema")
    low, high = STIFFENER_SECTION_BOUNDS
    out = {"shape": shape}
    for key in sorted(keys - {"shape"}):
        value = section[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not (
                (0 < value <= high) if key == "wall_mm" else (low <= value <= high)):
            raise InputError(f"Site et pose : {key} de la traverse hors bornes", code="schema")
        out[key] = float(value)
    if shape == "tube" and 2 * out["wall_mm"] >= min(out["depth_mm"], out["breadth_mm"]):
        raise InputError("Site et pose : paroi du tube trop épaisse pour sa section", code="schema")
    return out


def check_embedment(site, panel_height_mm):
    """Un panneau planté garde une partie hors sol : sa profondeur plantée reste sous sa hauteur.
    Vérifié à la création, à chaque configuration (y compris une hauteur réduite) et à l'analyse."""
    if site is not None and site.get("supports") == "ground_stakes" and site["embedment_mm"] >= panel_height_mm:
        raise InputError(
            f"Site et pose : profondeur plantée {fr(site['embedment_mm'])} mm pour un panneau de "
            f"{fr(panel_height_mm)} mm de haut ; elle doit rester inférieure à la hauteur pour laisser "
            "une partie hors sol.",
            code="schema",
        )


def default_site():
    return {"schema_version": 1, **DEFAULTS}


def resolve(site=None):
    """Valeurs utilisées par les indicateurs, chacune avec sa provenance.

    Une valeur égale au défaut provisoire reste citée comme provisoire, sauf si le projet
    nomme la source de ses valeurs de site (étude de vent, note du poseur…)."""
    values = validate(site) if site is not None else default_site()
    declared = site is not None
    origins = {
        key: "project_site"
        if declared and (
            values[key] != DEFAULTS[key]
            or (key == "supports" and "horizontal_stiffeners" in values)
            or values["source"]
        )
        else "provisional_default"
        for key in ("wind_pressure_kN_m2", "cp_net", "load_factor", "supports", "deflection_ratio")
    }
    return {
        **values,
        "origins": origins,
        "declared": declared,
        "design_pressure_kN_m2": values["wind_pressure_kN_m2"] * values["cp_net"] * values["load_factor"],
    }


def fr(value):
    return f"{value:g}".replace(".", ",")


def describe(resolved):
    """Phrase qui cite les valeurs de site et leur provenance."""

    def cite(key, text):
        origin = resolved["origins"][key]
        return text + (" (déclaré pour le site)" if origin == "project_site" else f" ({SOURCES[key]})")

    supports = SUPPORTS[resolved["supports"]]
    if resolved["supports"] == "posts_with_brackets":
        supports += f", {resolved['brackets_per_edge']} pattes par bord"
    if resolved["supports"] == "ground_stakes":
        supports += f", {fr(resolved['embedment_mm'])} mm enterrés"
    stiff = resolved.get("horizontal_stiffeners")
    if stiff:
        noun = "traverse horizontale" if stiff["count"] == 1 else "traverses horizontales"
        supports += f", {stiff['count']} {noun} ({stiff['profile']}, liaison sans jeu supposée)"
    return "; ".join(
        [
            cite("wind_pressure_kN_m2", f"vent {fr(resolved['wind_pressure_kN_m2'])} kN/m²"),
            cite("cp_net", f"cp_net {fr(resolved['cp_net'])}"),
            cite("load_factor", f"γ {fr(resolved['load_factor'])}"),
            cite("supports", f"appuis : {supports}"),
            cite("deflection_ratio", f"flèche admissible L/{fr(resolved['deflection_ratio'])}"),
        ]
    )
