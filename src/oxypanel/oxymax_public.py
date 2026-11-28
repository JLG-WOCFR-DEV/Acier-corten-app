"""Capacités qu'Oxymax publie sur son site, versionnées avec leur source et leur date.

Ces valeurs bornent le possible (taille des tables laser, plage d'épaisseurs de l'acier) ; elles ne
valent ni devis ni confirmation pour une matière ou une commande. Tout ce que le site ne dit pas
(ponts, évidements, trait de coupe, tolérances) reste dans `not_published` : l'application ne
l'invente pas. Le fichier `data/oxymax_public.json` sert aussi à l'interface.
"""

import json
from functools import lru_cache
from importlib.resources import files

from .model import InputError

SOURCE = "oxymax_public"
PATH = files("oxypanel").joinpath("data", "oxymax_public.json")


def _positive(value):
    return type(value) in (int, float) and 0 < value < 1e6


@lru_cache(maxsize=1)
def load():
    """Données publiées, validées à la lecture ; un fichier altéré est refusé, jamais corrigé."""
    data = json.loads(PATH.read_text(encoding="utf-8"))
    tables = data.get("laser", {}).get("tables_mm")
    steel = data.get("laser", {}).get("thickness_maximum_mm", {}).get("steel")
    low = data.get("laser", {}).get("thickness_minimum_mm")
    if (
        data.get("kind") != "OxymaxPublicCapabilities"
        or data.get("schema_version") != 1
        or not isinstance(tables, list)
        or not tables
        or not all(
            isinstance(t, dict) and _positive(t.get("width_mm")) and _positive(t.get("height_mm")) for t in tables
        )
        or not _positive(low)
        or not _positive(steel)
        or low >= steel
        or not all(str(s.get("url", "")).startswith("https://www.oxymax.fr/") for s in data.get("sources", {}).values())
    ):
        raise InputError("Capacités publiées d'Oxymax incompatibles ; fichier conservé")
    return data


def applies(supplier):
    """Les capacités d'Oxymax ne s'appliquent ni à un autre atelier ni à un autre profil.
    Sans fournisseur nommé, l'application cible Oxymax."""
    from .workshop_profile import supplier_key

    return not (supplier or "").strip() or supplier_key(supplier) == "oxymax"


def rule(supplier):
    """Bornes publiées pour l'analyse d'un panneau, ou None pour un autre fournisseur."""
    if not applies(supplier):
        return None
    data = load()
    laser = data["laser"]
    return {
        "source": SOURCE,
        "status": "provisional",
        "verified": data["verified"],
        "tables": [dict(t) for t in laser["tables_mm"]],
        "thickness_minimum_mm": float(laser["thickness_minimum_mm"]),
        "thickness_maximum_mm": float(laser["thickness_maximum_mm"]["steel"]),
        "urls": {key: row["url"] for key, row in data["sources"].items()},
    }


def table_fit(width_mm, height_mm, published):
    """Plus petite table laser publiée qui contient le panneau, dans un sens ou l'autre ; None sinon."""
    size = sorted((width_mm, height_mm))
    fits = [
        t for t in published["tables"] if all(a <= b for a, b in zip(size, sorted((t["width_mm"], t["height_mm"]))))
    ]
    return min(fits, key=lambda t: t["width_mm"] * t["height_mm"], default=None)


def findings(published, width_mm, height_mm, thickness_mm, finding):
    """Constats de capacité ; `finding` est la fabrique de constats de la géométrie."""
    if not published:
        return []
    cited = dict(rule_source=SOURCE, rule_status=published["status"], verified=published["verified"])
    out = []
    if table_fit(width_mm, height_mm, published) is None:
        largest = max(published["tables"], key=lambda t: t["width_mm"] * t["height_mm"])
        out.append(
            finding(
                "LASER_TABLE_EXCEEDED",
                "warning",
                "Panneau plus grand que la plus grande table laser publiée par Oxymax.",
                width_mm=width_mm,
                height_mm=height_mm,
                largest_table_mm=[largest["width_mm"], largest["height_mm"]],
                url=published["urls"]["laser"],
                **cited,
            )
        )
    if not published["thickness_minimum_mm"] <= thickness_mm <= published["thickness_maximum_mm"]:
        out.append(
            finding(
                "THICKNESS_OUTSIDE_PUBLISHED_RANGE",
                "warning",
                "Épaisseur hors de la plage de découpe laser de l'acier publiée par Oxymax.",
                thickness_mm=thickness_mm,
                minimum_mm=published["thickness_minimum_mm"],
                maximum_mm=published["thickness_maximum_mm"],
                url=published["urls"]["laser"],
                **cited,
            )
        )
    return out
