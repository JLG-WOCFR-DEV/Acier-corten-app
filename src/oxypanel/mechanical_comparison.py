"""Real-size mechanical solutions comparator on a single panel drawing (P1.4).

Compares mountings (two posts alone vs two posts with a horizontal mid-traverse vs
four edges, plus the project's declared mounting) and thicknesses at constant mounting
on the exact same geometry. Separates handling self-weight, installed self-weight,
the 600 Pa benchmark comparison pressure (never presented as a site wind load), and
the declared/provisional site wind.

Every row explicitly states its method (rapid Euler-Bernoulli estimate vs linked FEA
calculation vs absent physical measurement), FEA coverage before comparison, and
non-inference guardrails.
"""

import math

from . import flatness
from .mechanical_case import Material, strict
from .model import InputError
from .site_conditions import (
    DEFAULT_STIFFENER_PROFILE,
    DEFAULT_STIFFENER_SECTION,
    SUPPORTS,
    resolve as resolve_site,
    stiffener_section as validate_stiffener_section,
)
from .units import mass_kg as compute_mass_kg, pascals_to_MPa

GRAVITY_M_S2 = 9.80665

DEFAULT_BENCHMARK_PRESSURE_PA = 600.0
DEFAULT_THICKNESSES_MM = (3.0, 4.0, 5.0)
FEA_COVERED_SUPPORTS = {
    "four_edges": ("simply_supported_perimeter", "clamped_perimeter"),
}
VALIDITY_GUARDS = (
    "L'estimation rapide (poutre d'Euler-Bernoulli sur contours réels) ignore les effets de plaque 2D, les concentrations aux congés et la souplesse des fixations ; elle ne remplace ni un calcul éléments finis ni un essai.",
    "Déplacement hors plan, déplacement total et contrainte sont présentés séparément : une flèche convergée ne prouve pas la tenue en contrainte.",
    "Une décharge élastique linéaire ne prouve pas l'absence de pli permanent ; seule une loi élastoplastique ou un essai physique mesure la flèche résiduelle.",
    "Le scénario 600 Pa sert uniquement de base de comparaison entre variantes : il ne constitue pas la charge réglementaire d'un site réel.",
    "Toute modification du dessin, de l'épaisseur ou du montage périme les résultats éléments finis associés.",
)


def _normalize_thicknesses(thicknesses_mm, active_thickness_mm):
    if thicknesses_mm is None:
        values = list(DEFAULT_THICKNESSES_MM)
        if not any(math.isclose(t, active_thickness_mm, abs_tol=1e-6) for t in values):
            values.append(float(active_thickness_mm))
    else:
        if not isinstance(thicknesses_mm, (list, tuple)) or not 1 <= len(thicknesses_mm) <= 6:
            raise InputError("Comparateur mécanique : 1 à 6 épaisseurs requises.", code="schema")
        values = []
        for raw in thicknesses_mm:
            if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw) or not 0.5 <= raw <= 50.0:
                raise InputError("Comparateur mécanique : épaisseur entre 0,5 et 50 mm requise.", code="schema")
            val = float(raw)
            if not any(math.isclose(existing, val, abs_tol=1e-6) for existing in values):
                values.append(val)
    return sorted(values)


def _normalize_benchmark_pressure(pressure_Pa):
    if pressure_Pa is None:
        return DEFAULT_BENCHMARK_PRESSURE_PA
    if isinstance(pressure_Pa, bool) or not isinstance(pressure_Pa, (int, float)) or not math.isfinite(pressure_Pa):
        raise InputError("Comparateur mécanique : pression de comparaison finie requise.", code="schema")
    if not 50.0 <= float(pressure_Pa) <= 5000.0:
        raise InputError("Comparateur mécanique : pression de comparaison entre 50 et 5 000 Pa requise.", code="schema")
    return float(pressure_Pa)


def _handling_class(mass_kg, limit_kg=25.0):
    if mass_kg <= limit_kg:
        return "one_person"
    if mass_kg <= 2.0 * limit_kg:
        return "two_people"
    return "lifting_required"


def _match_fea_run(runs, panel_index, thickness_mm, mounting_id, revision_id):
    """Find the most recent completed FEA run covering this mounting & thickness, if any."""
    allowed_supports = FEA_COVERED_SUPPORTS.get(mounting_id)
    if not allowed_supports or not runs:
        return None
    best = None
    for run in reversed(runs):
        if run.get("panel") != panel_index or run.get("execution_status") != "completed":
            continue
        results = run.get("results")
        case = (run.get("data") or {}).get("case") or {}
        if not results or case.get("support") not in allowed_supports:
            continue
        run_t = case.get("thickness_mm")
        if run_t is None or not math.isclose(float(run_t), thickness_mm, abs_tol=1e-6):
            continue
        current = bool(run.get("current")) and (revision_id is None or run.get("revision") == revision_id)
        stale_reason = None
        if not current:
            if revision_id is not None and run.get("revision") != revision_id:
                stale_reason = f"Calculé sur la révision {run.get('revision')} (révision active : {revision_id})."
            else:
                stale_reason = "Calcul périmé par rapport aux paramètres actifs du projet."
        min_uz = results.get("min_uz_mm")
        max_uz = results.get("max_uz_mm")
        out_of_plane = None
        if min_uz is not None or max_uz is not None:
            out_of_plane = max(abs(float(min_uz or 0.0)), abs(float(max_uz or 0.0)))
        candidate = {
            "run_id": run["id"],
            "solver": run["solver"],
            "support": case["support"],
            "revision": run["revision"],
            "current": current,
            "stale_reason": stale_reason,
            "out_of_plane_mm": out_of_plane,
            "total_displacement_mm": float(results["max_displacement_mm"]),
            "max_von_mises_MPa": float(results["max_von_mises_MPa"]),
            "numerical_status": results.get("numerical_status", "not_evaluated"),
            "qualification_status": run.get("qualification_status", "not_evaluated"),
        }
        if current:
            return candidate
        if best is None:
            best = candidate
    return best


def _eval_beam_case(mounting_id, sections_cache, width, height, thickness_mm, pressure_MPa, gamma, E_MPa,
                    yield_MPa, deflection_ratio, stiffener_count=1, stiffener_section=None, embedment_mm=None):
    """Evaluate a single mounting under uniform normal pressure (service + design)."""
    along_x = sections_cache["along_x"]
    along_y = sections_cache["along_y"]
    service_p = pressure_MPa
    design_p = pressure_MPa * gamma

    if mounting_id in ("two_posts", "posts_with_brackets"):
        d_s, _, _ = flatness.beam(along_x, width, height, thickness_mm, service_p, E_MPa)
        _, s_d, crit = flatness.beam(along_x, width, height, thickness_mm, design_p, E_MPa)
        return _pack_normal(d_s, width / deflection_ratio, s_d, yield_MPa, [crit, height / 2.0])

    if mounting_id == "top_bottom_rails":
        d_s, _, _ = flatness.beam(along_y, height, width, thickness_mm, service_p, E_MPa)
        _, s_d, crit = flatness.beam(along_y, height, width, thickness_mm, design_p, E_MPa)
        return _pack_normal(d_s, height / deflection_ratio, s_d, yield_MPa, [width / 2.0, crit])

    if mounting_id == "ground_stakes":
        emb = float(embedment_mm)
        free = height - emb
        d_s, _, _ = flatness.ground_cantilever(along_y, height, emb, width, thickness_mm, service_p, E_MPa)
        _, s_d, crit = flatness.ground_cantilever(along_y, height, emb, width, thickness_mm, design_p, E_MPa)
        return _pack_normal(d_s, 2.0 * free / deflection_ratio, s_d, yield_MPa, [width / 2.0, crit])

    if mounting_id == "four_edges":
        dx_s, _, _ = flatness.beam(along_x, width, height, thickness_mm, service_p, E_MPa)
        _, sx_d, cx = flatness.beam(along_x, width, height, thickness_mm, design_p, E_MPa)
        dy_s, _, _ = flatness.beam(along_y, height, width, thickness_mm, service_p, E_MPa)
        _, sy_d, cy = flatness.beam(along_y, height, width, thickness_mm, design_p, E_MPa)
        if not math.isfinite(sy_d) or (math.isfinite(sx_d) and sx_d <= sy_d):
            return _pack_normal(dx_s, width / deflection_ratio, sx_d, yield_MPa, [cx, height / 2.0])
        return _pack_normal(dy_s, height / deflection_ratio, sy_d, yield_MPa, [width / 2.0, cy])

    if mounting_id == "two_posts_mid_traverse":
        sub_span = height / (stiffener_count + 1)
        along_ys = sections_cache["along_ys"]
        check = flatness.stiffener_check(
            stiffener_section, width, sub_span, design_p, gamma, E_MPa, deflection_ratio
        )
        d_post_s, _, _ = flatness.beam(along_x, width, height, thickness_mm, service_p, E_MPa)
        _, s_post_d, cx = flatness.beam(along_x, width, height, thickness_mm, design_p, E_MPa)
        d_stiff_s, _, _ = flatness.stiffened_beam(
            along_ys, height, stiffener_count, width, thickness_mm, service_p, E_MPa
        )
        _, s_stiff_d, cy = flatness.stiffened_beam(
            along_ys, height, stiffener_count, width, thickness_mm, design_p, E_MPa
        )
        # If the traverse is effective and gives lower stress than posts alone, it governs.
        if check["effective"] and math.isfinite(s_stiff_d) and (not math.isfinite(s_post_d) or s_stiff_d <= s_post_d):
            out = _pack_normal(d_stiff_s, sub_span / deflection_ratio, s_stiff_d, yield_MPa, [width / 2.0, cy])
        else:
            out = _pack_normal(d_post_s, width / deflection_ratio, s_post_d, yield_MPa, [cx, height / 2.0])
        out["stiffener"] = {
            "status": check["status"],
            "effective": bool(check["effective"]),
            "deflection_mm": check.get("deflection_mm"),
            "deflection_limit_mm": check.get("deflection_limit_mm"),
            "max_stress_MPa": check.get("max_stress_MPa"),
            "yield_MPa": check.get("yield_MPa"),
        }
        return out

    raise InputError(f"Montage inconnu : {mounting_id}", code="schema")


def _pack_normal(deflection_mm, limit_mm, stress_MPa, yield_MPa, position_mm):
    finite = math.isfinite(deflection_mm) and math.isfinite(stress_MPa)
    return {
        "out_of_plane_mm": float(deflection_mm) if finite else None,
        "deflection_limit_mm": float(limit_mm),
        "max_stress_MPa": float(stress_MPa) if finite else None,
        "yield_ratio": float(stress_MPa / yield_MPa) if finite and yield_MPa else None,
        "position_mm": [float(position_mm[0]), float(position_mm[1])],
    }


def compare_mechanical_solutions(
    geometry,
    settings,
    *,
    material=None,
    site=None,
    thicknesses_mm=None,
    stiffener_section=None,
    stiffener_profile=None,
    benchmark_pressure_Pa=DEFAULT_BENCHMARK_PRESSURE_PA,
    panel_index=1,
    revision_id=None,
    runs=None,
):
    """Compare mountings and thicknesses on the exact same geometry.

    Always distinguishes rapid beam estimates from linked FEA calculations and
    absent physical measurements, and separates 600 Pa benchmark comparison
    from declared/provisional site wind and self-weight cases.
    """
    resolved_site = site if site is not None and "origins" in site else resolve_site(site)
    width = float(settings.panel_width_mm)
    height = float(settings.panel_height_mm)
    active_t = float(settings.thickness_mm)
    thicknesses = _normalize_thicknesses(thicknesses_mm, active_t)
    bench_pa = _normalize_benchmark_pressure(benchmark_pressure_Pa)

    # Resolve material properties identically to flatness.py
    if material is not None:
        mat = material if isinstance(material, Material) else strict(Material, material)
        E_MPa = float(mat.E_MPa)
        density = float(mat.density_kg_m3)
        yield_MPa = float(mat.yield_strength_MPa) if mat.yield_strength_MPa is not None else None
        yield_source = "project_material" if yield_MPa is not None else "missing_from_project_material"
        material_name = mat.name
    else:
        E_MPa = flatness.DEFAULTS["E_MPa"]
        density = float(settings.density_kg_m3)
        yield_MPa = flatness.DEFAULTS["yield_MPa"]
        yield_source = "provisional_default"
        material_name = "S355J2W provisoire (par défaut)"

    # Resolve traverse section: explicit arg > declared site stiffener > default 40x40x3 tube
    declared_stiff = resolved_site.get("horizontal_stiffeners")
    stiff_count = 1
    if stiffener_section is not None:
        section = validate_stiffener_section(stiffener_section)
        profile_label = (stiffener_profile or DEFAULT_STIFFENER_PROFILE).strip()
    elif declared_stiff and "section" in declared_stiff:
        section = validate_stiffener_section(declared_stiff["section"])
        profile_label = declared_stiff["profile"]
        stiff_count = int(declared_stiff["count"])
    else:
        section = dict(DEFAULT_STIFFENER_SECTION)
        profile_label = (stiffener_profile or (declared_stiff["profile"] if declared_stiff else DEFAULT_STIFFENER_PROFILE)).strip()

    # Pre-compute contour sections once for all thicknesses & mountings.
    n = int(flatness.DEFAULTS["section_samples"])
    frac = flatness.DEFAULTS["load_path_fraction"]
    step = flatness.DEFAULTS["continuity_step_mm"]
    edges = flatness._edges(geometry)
    along_x, _ = flatness.sections(edges, width, height, n, width * frac, step)
    along_y, _ = flatness.sections(edges[:, [1, 0, 3, 2]], height, width, n, height * frac, step)
    sub_span = height / (stiff_count + 1)
    along_ys, _ = flatness.sections(edges[:, [1, 0, 3, 2]], height, width, n, sub_span * frac, step)
    sections_cache = {"along_x": along_x, "along_y": along_y, "along_ys": along_ys}

    # Build mounting catalog: always two_posts, two_posts_mid_traverse, four_edges, plus declared if distinct.
    mountings = [
        {
            "id": "two_posts",
            "label": "Deux poteaux latéraux seuls",
            "fea_covered": False,
            "fea_coverage_note": "Estimation rapide uniquement : les deux poteaux latéraux seuls ne sont pas encore modélisés dans le solveur éléments finis du worker.",
        },
        {
            "id": "two_posts_mid_traverse",
            "label": (
                f"Deux poteaux + {stiff_count} traverse horizontale ({profile_label})"
                if stiff_count == 1
                else f"Deux poteaux + {stiff_count} traverses horizontales ({profile_label})"
            ),
            "fea_covered": False,
            "fea_coverage_note": "Estimation rapide uniquement : le couplage tôle + traverse horizontale n'est pas encore modélisé dans le solveur éléments finis du worker.",
        },
        {
            "id": "four_edges",
            "label": "Cadre sur les quatre bords",
            "fea_covered": True,
            "fea_coverage_note": "Couvert en éléments finis par les appuis « pourtour simplement appuyé » ou « pourtour encastré » (hors souplesse réelle du cadre et des fixations).",
        },
    ]
    declared_support = resolved_site["supports"]
    if declared_support not in ("two_posts", "four_edges"):
        mountings.append(
            {
                "id": declared_support,
                "label": f"Montage du projet : {SUPPORTS[declared_support]}",
                "fea_covered": False,
                "fea_coverage_note": "Estimation rapide uniquement : ce montage de site n'a pas d'appui équivalent dans le solveur éléments finis du worker.",
            }
        )

    solidity = float(geometry.area / (width * height))
    cp, cp_rule = flatness.pressure_coefficient(resolved_site["cp_net"], solidity)
    gamma = float(resolved_site["load_factor"])
    site_service_MPa = float(resolved_site["wind_pressure_kN_m2"] * cp * 1e-3)
    site_design_kN_m2 = float(resolved_site["wind_pressure_kN_m2"] * cp * gamma)
    bench_MPa = pascals_to_MPa(bench_pa)
    deflection_ratio = float(resolved_site["deflection_ratio"])
    embedment_mm = resolved_site.get("embedment_mm")

    rows = []
    for mounting in mountings:
        mid = mounting["id"]
        for t in thicknesses:
            mass_kg = float(compute_mass_kg(geometry.area, t, density))
            weight_N = float(mass_kg * GRAVITY_M_S2)
            # Flat handling self-weight pressure on the steel area (converted to gross panel load for beam())
            flat_gross_pressure_MPa = float(weight_N / (width * height))
            d_flat, s_flat, x_flat = flatness.beam(along_x, width, height, t, flat_gross_pressure_MPa, E_MPa)
            flat_finite = math.isfinite(d_flat) and math.isfinite(s_flat)

            # Benchmark normal pressure: 600 Pa (service = design, gamma = 1.0 — pure comparison load!)
            bench_res = _eval_beam_case(
                mid,
                sections_cache,
                width,
                height,
                t,
                bench_MPa,
                1.0,
                E_MPa,
                yield_MPa,
                deflection_ratio,
                stiffener_count=stiff_count,
                stiffener_section=section,
                embedment_mm=embedment_mm,
            )
            # Site wind: service deflection under wind*cp, design stress under wind*cp*gamma
            site_res = _eval_beam_case(
                mid,
                sections_cache,
                width,
                height,
                t,
                site_service_MPa,
                gamma,
                E_MPa,
                yield_MPa,
                deflection_ratio,
                stiffener_count=stiff_count,
                stiffener_section=section,
                embedment_mm=embedment_mm,
            )
            fea_match = _match_fea_run(runs, panel_index, t, mid, revision_id)

            rows.append(
                {
                    "mounting_id": mid,
                    "mounting_label": mounting["label"],
                    "thickness_mm": t,
                    "is_active_thickness": math.isclose(t, active_t, abs_tol=1e-6),
                    "method": "rapid_estimate",
                    "fea_covered": mounting["fea_covered"],
                    "fea_coverage_note": mounting["fea_coverage_note"],
                    "fea_match": fea_match,
                    "physical_measurement": "absent",
                    "handling_self_weight": {
                        "mass_kg": mass_kg,
                        "weight_N": weight_N,
                        "handling_class": _handling_class(mass_kg),
                        "flat_out_of_plane_mm": float(d_flat) if flat_finite else None,
                        "flat_stress_MPa": float(s_flat) if flat_finite else None,
                        "position_mm": [float(x_flat), height / 2.0],
                    },
                    "installed_self_weight": {
                        "weight_N": weight_N,
                        "load_direction": "in_plane_vertical",
                        "buckling_assessed": False,
                        "note": "En pose verticale, le poids propre agit dans le plan ; le flambement exige une étude de stabilité dédiée.",
                    },
                    "benchmark_normal": {
                        "pressure_Pa": bench_pa,
                        "is_site_load": False,
                        **bench_res,
                    },
                    "site_wind": {
                        "wind_pressure_kN_m2": float(resolved_site["wind_pressure_kN_m2"]),
                        "cp_net": float(resolved_site["cp_net"]),
                        "pressure_coefficient": float(cp),
                        "pressure_coefficient_rule": cp_rule,
                        "load_factor": gamma,
                        "design_pressure_kN_m2": site_design_kN_m2,
                        "site_declared": bool(resolved_site["declared"]),
                        **site_res,
                    },
                }
            )

    # Summarize direct gain from adding the mid-traverse at benchmark_pressure_Pa for each thickness.
    by_key = {(r["mounting_id"], r["thickness_mm"]): r for r in rows}
    traverse_gain = []
    for t in thicknesses:
        without = by_key[("two_posts", t)]["benchmark_normal"]
        with_tr = by_key[("two_posts_mid_traverse", t)]["benchmark_normal"]
        d0, d1 = without["out_of_plane_mm"], with_tr["out_of_plane_mm"]
        s0, s1 = without["max_stress_MPa"], with_tr["max_stress_MPa"]
        reduction = ((d0 - d1) / d0 * 100.0) if (d0 is not None and d1 is not None and d0 > 0) else None
        stiff_info = with_tr.get("stiffener") or {}
        traverse_gain.append(
            {
                "thickness_mm": t,
                "pressure_Pa": bench_pa,
                "deflection_without_traverse_mm": d0,
                "deflection_with_traverse_mm": d1,
                "deflection_reduction_percent": float(reduction) if reduction is not None else None,
                "stress_without_traverse_MPa": s0,
                "stress_with_traverse_MPa": s1,
                "stiffener_effective": bool(stiff_info.get("effective", False)),
                "stiffener_status": stiff_info.get("status", "unverified"),
            }
        )

    return {
        "schema_version": 1,
        "purpose": "mechanical_solutions_comparison",
        "panel": int(panel_index),
        "revision_id": revision_id,
        "width_mm": width,
        "height_mm": height,
        "active_thickness_mm": active_t,
        "thicknesses_mm": thicknesses,
        "solidity": solidity,
        "benchmark_pressure_Pa": bench_pa,
        "benchmark_note": (
            f"Scénario de comparaison du banc à {bench_pa:g} Pa en pression normale uniforme : "
            "sert à comparer les montages et épaisseurs, sans remplacer la charge de vent du site."
        ),
        "material": {
            "name": material_name,
            "E_MPa": E_MPa,
            "density_kg_m3": density,
            "yield_strength_MPa": yield_MPa,
            "yield_source": yield_source,
        },
        "stiffener": {
            "count": stiff_count,
            "profile": profile_label,
            "section": section,
        },
        "mountings": mountings,
        "rows": rows,
        "traverse_gain": traverse_gain,
        "validity_guards": list(VALIDITY_GUARDS),
    }
