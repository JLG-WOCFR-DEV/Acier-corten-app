"""Up to three distinct answers of one reinforcement search, and the compromises between them.

The search keeps the stiffest path. Here the geometries it screened on the way are looked at
again: the shortest visible link and the lightest addition that still bring a fair share of the
gain. Each one kept is then calculated on the verification meshes by the search. Two answers
that draw the same metal are one answer carrying both names; none is invented to reach three.
"""

import math

from .model import InputError

ROLES = ("min_deflection", "short_link", "min_mass")
SHARE_OF_GAIN = 0.5
SAME_METAL_MM2 = 5.0
SAME_METAL_FRACTION = 0.02
# Below these gaps two options are equal for the eye, the scale or the mesh.
EQUAL = {"deflection_mm": 0.01, "added_mass_g": 0.1, "visible_length_mm": 0.5, "added_cut_mm": 1.0}


def _fr(value, spec="g"):
    return format(value, spec).replace(".", ",")


def visible_length(steps):
    """Length of the bars added by bridges, end to end; fillets and thickening draw no bar."""
    return sum(
        math.dist(a, b)
        for step in steps
        if step["kind"] == "bridge"
        for a, b in zip(step["points"], step["points"][1:])
    )


def over_long(step, limit_mm):
    """Refusal reason of a bridge longer than the limit, or None."""
    if limit_mm is None or step["kind"] != "bridge" or (length := visible_length([step])) <= limit_mm + 1e-6:
        return None
    return f"Pont de {_fr(length, '.1f')} mm, plus long que la limite de {_fr(limit_mm)} mm."


def same_metal(first, second, original):
    """Two reinforcements the eye would not tell apart."""
    difference = first.symmetric_difference(second).area
    added = max(first.difference(original).area, second.difference(original).area)
    return difference <= max(SAME_METAL_MM2, SAME_METAL_FRACTION * added)


def pick(original, main, pool, *, baseline_mm, target_mm=None):
    """Other screened geometries worth a full calculation. ``main`` and ``pool`` hold ``steps``, ``geometry``, ``screen_mm``.

    An option has to hold the target when the main answer does, otherwise to bring at least half
    of its gain: a bar of no use is not a compromise. A name the main answer already deserves brings
    no other option. Returns (options, admitted deflection)."""
    main_mm = main["screen_mm"]
    if target_mm is not None and main_mm <= target_mm:
        admitted = target_mm
    else:
        admitted = baseline_mm - SHARE_OF_GAIN * (baseline_mm - main_mm)
    useful = [item for item in pool if item["screen_mm"] <= admitted]
    for item in [main, *useful]:
        item["length"] = visible_length(item["steps"])
        item["area"] = item["geometry"].difference(original).area
    chosen = []
    for candidates, order in (
        # A short link is a link: rounding a corner draws none and competes on its mass.
        ([item for item in [main, *useful] if item["length"] > 0], lambda i: (i["length"], i["area"], i["screen_mm"])),
        ([main, *useful], lambda i: (i["area"], i["screen_mm"])),
    ):
        best = min(candidates, key=order, default=None)
        if best is None or best is main:
            continue
        if not any(same_metal(best["geometry"], other["geometry"], original) for other in [main, *chosen]):
            chosen.append(best)
    return chosen, admitted


def measure(original, geometry, steps, kg_per_mm2):
    added = geometry.difference(original).area
    return {
        "added_area_mm2": round(added, 3),
        "added_mass_g": round(added * kg_per_mm2 * 1000, 3),
        "visible_length_mm": round(visible_length(steps), 3),
        "added_cut_mm": round(geometry.length - original.length, 3),
    }


def name_roles(solutions):
    """Give each name to the calculated solution that holds it on the finest mesh, ties included once."""
    done = [item for item in solutions if item["status"] == "calculated"]
    keys = {
        "min_deflection": lambda i: (i["deflection_mm"], i["added_mass_g"]),
        "short_link": lambda i: (i["visible_length_mm"], i["added_mass_g"]),
        "min_mass": lambda i: (i["added_mass_g"], i["deflection_mm"]),
    }
    for item in solutions:
        item["roles"] = []
    # A name only separates answers: a single one is just « the » answer.
    if len(done) > 1:
        for role in ROLES:
            named = [item for item in done if role != "short_link" or item["visible_length_mm"] > 0]
            if named:
                min(named, key=keys[role])["roles"].append(role)
    return solutions


def _overload(mass_kg, limit_kg):
    return None not in (mass_kg, limit_kg) and mass_kg > limit_kg


def eliminated(solution, *, target_mm=None, max_bridge_length_mm=None, handling_limit_kg=None, base_mass_kg=None):
    """Reasons that rule an option out before any comparison of its figures."""
    if solution["status"] != "calculated":
        return [solution["reason"] or "Restant à calculer."]
    reasons = []
    if solution["new_findings"]:
        reasons.append("Ajoute des constats de découpe que le dessin actuel n’a pas.")
    if _overload(solution["mass_kg"], handling_limit_kg) and not _overload(base_mass_kg, handling_limit_kg):
        reasons.append(
            f"Masse de tôle {_fr(solution['mass_kg'], '.2f')} kg, au-delà des {_fr(handling_limit_kg)} kg "
            "qu’une personne manipule seule."
        )
    if target_mm is not None and solution["deflection_mm"] > target_mm:
        reasons.append("Flèche visée non tenue.")
    reasons += [reason for step in solution["steps"] if (reason := over_long(step, max_bridge_length_mm))]
    return reasons


def _beats(first, second):
    """``first`` is at least as good everywhere and better somewhere, beyond what the mesh or the eye tells."""
    gaps = []
    for key, equal in EQUAL.items():
        margin = equal * max(first[key], second[key]) if key == "deflection_mm" else equal
        gap = second[key] - first[key]
        gaps.append(0 if abs(gap) <= margin else gap)
    return min(gaps) >= 0 and max(gaps) > 0


def rank(solutions, **limits):
    """Rule out first, then keep the options no other one beats on every count at once.

    An excluded option never decides the fate of another, however low its deflection."""
    for item in solutions:
        item["excluded"] = eliminated(item, **limits)
        # Two people were needed before any reinforcement: said on each option, it rules none out.
        item["two_people"] = _overload(item["mass_kg"], limits.get("handling_limit_kg"))
    remaining = [item for item in solutions if not item["excluded"]]
    for item in solutions:
        item["beaten_by"] = (
            []
            if item["excluded"]
            else [other["name"] for other in remaining if other is not item and _beats(other, item)]
        )
    return solutions


def check_limit(value):
    if value is None:
        return None
    from .mechanical_case import number

    limit = number(value, "longueur maximale de pont", 0.1, 1e4)
    if limit < 4.0:
        raise InputError("Longueur maximale de pont : au moins 4 mm, la plus courte liaison cherchée.")
    return limit
