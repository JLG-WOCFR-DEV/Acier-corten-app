"""Roadmap B3/B4: bounded local composition variants, rhythm derivation and band combination.

Generates up to 9 deterministic candidates (3 layouts x 3 seeds), deduplicates by exact
fingerprint then translation-aligned interior silhouette distance, verifies A2 protected
drawing zones and B2 locked/opening rules, and supports read-only rhythm derivation and
two-variant band combination with reconstructed seam joints.
"""
from __future__ import annotations

from pathlib import Path
import tempfile
import time
from shapely import normalize as normalize_geometry, wkt
from shapely.affinity import translate
from shapely.geometry import LineString, box
from shapely.ops import unary_union

from . import projects
from .composition_recipe import (
    CLEAR_OPENING_AREA_TOLERANCE_MM2,
    DENSE_BANDS,
    FAMILIES,
    FAMILY_LAYOUTS,
    _band_metal_ratios,
    generate_composition,
    validate_composition,
)
from .corrections import _preserved_rects, check_preserved, check_zone_conflicts
from .cutting_workflow import prepare_project_analysis
from .geometry import polygons
from .mechanical_case import digest, file_digest, strict
from .model import InputError, Settings
from .svg import write_svg

SILHOUETTE_MIN_DISTANCE = 0.08
MAX_CANDIDATES = 9
MAX_ALTERNATIVES = 2
SEED_OFFSETS = (0, 17, 37)
_RHYTHM_SHIFTS = (
    (0.76, 11, 0),
    (1.28, 23, 0),
    (0.68, 37, 1),
    (1.38, 53, 2),
    (0.84, 71, 1),
    (1.18, 89, 2),
)
_DERIVE_ACTIONS = ("vary_rhythm", "combine_band")
_KEEP_BANDS = ("bottom", "top")
_BAND_LABELS = ("bas", "centre", "haut")

_LAYOUT_LABELS = {
    "offcenter_grove": "Bosquet décentré",
    "vertical_curtain": "Rideau vertical",
    "diagonal_opening": "Ouverture diagonale",
    "single_trunk": "Tronc unique",
    "twin_trees": "Deux arbres bord à bord",
    "continuous_canopy": "Canopée continue",
    "lower_masses": "Grandes masses en bas",
    "sparse_canopy": "Feuilles espacées en haut",
    "light_clearings": "Réserves de lumière irrégulières",
    "slow_swell": "Grande houle lente",
    "dual_rhythm": "Interférences de deux rythmes",
    "oblique_ribbons": "Rubans obliques",
    "regular_grid": "Maille régulière",
    "local_gradient": "Gradient local",
    "direction_shift": "Transition de direction",
}


def map_brief_dense_zones(value):
    """Map B1 brief dense_zones to deterministic engine dense_band.

    'left' and 'right' stay image/prompt guidance only until the engine models them.
    """
    if value in DENSE_BANDS:
        return value, None
    if value in ("left", "right"):
        return "none", f"dense_zones='{value}' reste une indication d’image (non pilotée géométriquement en v2)."
    return "none", None


def interior_motif(geometry, width, height, border_mm, bindings_y=(), binding_width_mm=0.0):
    """Extract the motif excluding the fixed outer frame and horizontal bindings."""
    top_border = max(border_mm, min(border_mm * 1.4, height * 0.08))
    bottom_border = max(border_mm, min(border_mm * 1.6, height * 0.09))
    inner = box(border_mm, top_border, width - border_mm, height - bottom_border)
    motif = geometry.intersection(inner)
    if bindings_y and binding_width_mm > 0:
        bands = unary_union(
            [LineString([(0.0, by), (width, by)]).buffer(binding_width_mm / 2.0, quad_segs=4) for by in bindings_y]
        )
        motif = motif.difference(bands)
    return motif


def translation_aligned_silhouette_distance(motif_a, motif_b):
    """Symmetric-difference area divided by union area after aligning centroids in translation.

    Pure translations yield distance ~0.0; equal densities with distinct silhouettes remain distinct.
    """
    if motif_a.is_empty and motif_b.is_empty:
        return 0.0
    if motif_a.is_empty or motif_b.is_empty:
        return 1.0
    ca = motif_a.centroid
    cb = motif_b.centroid
    aligned_b = translate(motif_b, xoff=ca.x - cb.x, yoff=ca.y - cb.y)
    union_area = float(motif_a.union(aligned_b).area)
    if union_area <= 1e-9:
        return 0.0
    sym_area = float(motif_a.symmetric_difference(aligned_b).area)
    return round(sym_area / union_area, 4)


def _closed_contours(geometry):
    polys = polygons(geometry)
    return len(polys) + sum(len(p.interiors) for p in polys)


def _card_metrics(prepared, geometry, settings, svg_text):
    analysis = prepared.analyze(geometry)
    metrics = analysis["metrics"]
    findings = analysis["findings"]
    width = float(settings.panel_width_mm)
    height = float(settings.panel_height_mm)
    return {
        "svg": svg_text,
        "metal_ratio": round(1.0 - metrics["open_area_percent"] / 100.0, 4),
        "open_area_percent": round(float(metrics["open_area_percent"]), 2),
        "mass_kg": round(float(metrics["mass_kg"]), 4),
        "cut_length_mm": round(float(metrics["cut_length_mm"]), 2),
        "closed_contours": _closed_contours(geometry),
        "findings_count": len(findings),
        "findings_codes": sorted({f["code"] for f in findings}),
        "band_metal_ratios": _band_metal_ratios(geometry, width, height),
        "normalized_sha256": digest(normalize_geometry(geometry).wkt),
    }


def _render_svg(geometry, settings):
    with tempfile.TemporaryDirectory(prefix="acier-b3-svg-") as tmp:
        return write_svg(Path(tmp) / "card.svg", geometry, settings.panel_width_mm, settings.panel_height_mm)


def compute_consequences(ref_geom, ref_card, target_geom, target_card, settings):
    """Quantify metal, mass, estimated pierces, nominal cut length and modified regions."""
    width = float(settings.panel_width_mm)
    height = float(settings.panel_height_mm)
    plate_area = width * height
    sym = ref_geom.symmetric_difference(target_geom)
    mod_area = float(sym.area)
    mod_pct = round((mod_area / plate_area) * 100.0, 2) if plate_area > 0 else 0.0
    mod_bbox = None
    if not sym.is_empty and mod_area > 1e-6:
        minx, miny, maxx, maxy = sym.bounds
        bw = round(max(0.0, maxx - minx), 2)
        bh = round(max(0.0, maxy - miny), 2)
        if bw > 0 and bh > 0:
            mod_bbox = [round(max(0.0, minx), 2), round(max(0.0, miny), 2), bw, bh]

    band_h = height / 3.0
    # Panel coordinates: y=0 top, y=height bottom -> order matches band_metal_ratios [bas, centre, haut].
    band_boxes = (
        box(0.0, 2.0 * band_h, width, height),
        box(0.0, band_h, width, 2.0 * band_h),
        box(0.0, 0.0, width, band_h),
    )
    modified_bands = [
        _BAND_LABELS[i]
        for i in range(3)
        if float(sym.intersection(band_boxes[i]).area) > 1.0
    ]
    return {
        "metal_ratio_delta": round(target_card["metal_ratio"] - ref_card["metal_ratio"], 4),
        "mass_delta_kg": round(target_card["mass_kg"] - ref_card["mass_kg"], 4),
        "piercings_delta": int(target_card["closed_contours"] - ref_card["closed_contours"]),
        "cut_length_delta_mm": round(target_card["cut_length_mm"] - ref_card["cut_length_mm"], 2),
        "findings_delta": int(target_card["findings_count"] - ref_card["findings_count"]),
        "modified_area_mm2": round(mod_area, 2),
        "modified_area_percent": mod_pct,
        "modified_bands": modified_bands,
        "modified_bbox_mm": mod_bbox,
    }


def _study_arbitration_summary(brief):
    if brief and isinstance(brief.get("arbitration"), dict):
        arb = brief["arbitration"]
        if arb.get("choice") == "explore_study":
            return {
                "choice": "explore_study",
                "author": arb.get("author", ""),
                "reason": arb.get("reason", ""),
                "max_open_percent": (arb.get("rule_reference") or {}).get("max_open_percent"),
            }
    return None


def propose_composition_variants(
    root,
    panel,
    *,
    family="bamboo",
    base_seed=1,
    dense_zones="none",
    opening_zone=None,
    opening_mode="leafless",
    locked_zones=None,
    preserved_zones=None,
    cane_count=4,
    border_mm=None,
    binding_heights_ratio=None,
):
    """Generate and filter up to 9 bounded bamboo candidates; return witness + at most 2 alternatives.

    Read-only: never modifies the project, active revision, or recipe on disk.
    """
    t_total0 = time.perf_counter()
    if family not in FAMILIES:
        raise InputError(f"Famille de composition inconnue : {family}. Familles prises en charge : {', '.join(FAMILIES)}.")
    if type(base_seed) is not int or not 0 <= base_seed <= 2**31 - 1 - max(SEED_OFFSETS):
        raise InputError("Graine de base invalide.")

    root, project = projects.load(root)
    revision, folder, report = projects.active(root, project)
    if type(panel) is not int or not 1 <= panel <= len(report["panels"]):
        raise InputError("Panneau inconnu.")
    settings = strict(Settings, project["settings"])
    original_geom = wkt.loads((folder / f"panel-{panel:02d}.wkt").read_text())

    prepared = prepare_project_analysis(root, settings, project=project)
    brief = prepared.brief
    brief_sha = file_digest(root / "cutting-brief.json") if brief is not None else None
    brief_reserved = (brief["spec"].get("protected_zones") or []) if brief else []
    combined_locked = list(locked_zones or []) or list(brief_reserved)

    zones, preserved_geom = _preserved_rects(preserved_zones, settings)
    check_zone_conflicts(original_geom, preserved_geom, combined_locked)

    dense_band, dense_note = map_brief_dense_zones(dense_zones)
    gen_version = 2 if opening_mode == "clear" else 1

    # Witness card (fixed original panel).
    original_card = _card_metrics(prepared, original_geom, settings, _render_svg(original_geom, settings))
    width, height = float(settings.panel_width_mm), float(settings.panel_height_mm)
    default_border = border_mm if border_mm is not None else max(float(settings.ligament_alert_mm), min(45.0, min(width, height) * 0.06))
    ratios = binding_heights_ratio if binding_heights_ratio is not None else [0.34, 0.66]
    bindings_y = [round(height * r, 2) for r in ratios]
    binding_w = min(45.0, max(12.0, height * 0.028))
    original_motif = interior_motif(original_geom, width, height, default_border, bindings_y, binding_w)

    # Check conflict between clear opening and preserved zones upfront.
    if opening_zone is not None and opening_mode == "clear" and preserved_geom is not None:
        ox, oy, ow, oh = opening_zone
        obox = box(ox, oy, ox + ow, oy + oh)
        if obox.intersection(preserved_geom).intersection(original_geom).area > CLEAR_OPENING_AREA_TOLERANCE_MM2:
            raise InputError(
                f"Conflit entre fenêtre entièrement vide {opening_zone} et zone de dessin protégée contenant du métal."
            )

    retained = []
    retained_motifs = [original_motif]
    seen_hashes = {original_card["normalized_sha256"]}
    rejected = []
    tried = 0

    candidates = [
        (layout, base_seed + offset)
        for offset in SEED_OFFSETS
        for layout in FAMILY_LAYOUTS[family]
    ][:MAX_CANDIDATES]

    for layout, seed in candidates:
        tried += 1
        t0 = time.perf_counter()
        cid = f"{family}-{layout}-s{seed}"
        label = f"{_LAYOUT_LABELS[layout]} · graine {seed}"
        params = {
            "family": family,
            "generator_version": gen_version,
            "seed": seed,
            "layout": layout,
            "cane_count": cane_count,
            "dense_band": dense_band,
            **({"opening_zone": opening_zone, "opening_mode": opening_mode} if opening_zone is not None else {}),
            **({"border_mm": border_mm} if border_mm is not None else {}),
            **({"binding_heights_ratio": ratios} if binding_heights_ratio is not None else {}),
            **({"locked_zones": combined_locked} if combined_locked else {}),
            **({"source_links": {"brief_sha256": brief_sha, "deterministic": True}} if brief_sha else {}),
        }
        try:
            validated = validate_composition(params, settings)
            cand_geom, cand_report = generate_composition(settings, validated)
            if preserved_geom is not None:
                check_preserved(original_geom, cand_geom, preserved_geom, "composition")
        except InputError as exc:
            rejected.append(
                {
                    "id": cid,
                    "label": label,
                    "layout": layout,
                    "seed": seed,
                    "category": "constraint",
                    "reason": str(exc),
                    "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            )
            continue

        cand_hash = cand_report["normalized_sha256"]
        if cand_hash in seen_hashes:
            rejected.append(
                {
                    "id": cid,
                    "label": label,
                    "layout": layout,
                    "seed": seed,
                    "category": "duplicate_fingerprint",
                    "reason": "Doublon exact (empreinte géométrique identique à une option déjà retenue).",
                    "normalized_sha256": cand_hash,
                    "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            )
            continue

        cand_motif = interior_motif(
            cand_geom, width, height, validated["border_mm"], cand_report["bindings_y_mm"], validated["binding_width_mm"]
        )
        min_dist = min(translation_aligned_silhouette_distance(prev, cand_motif) for prev in retained_motifs)
        if min_dist < SILHOUETTE_MIN_DISTANCE:
            rejected.append(
                {
                    "id": cid,
                    "label": label,
                    "layout": layout,
                    "seed": seed,
                    "category": "duplicate_silhouette",
                    "reason": (
                        f"Silhouette trop proche après alignement en translation "
                        f"(écart {min_dist * 100:.1f} % < seuil {SILHOUETTE_MIN_DISTANCE * 100:.0f} %)."
                    ),
                    "silhouette_distance": min_dist,
                    "normalized_sha256": cand_hash,
                    "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            )
            continue

        if len(retained) >= MAX_ALTERNATIVES:
            rejected.append(
                {
                    "id": cid,
                    "label": label,
                    "layout": layout,
                    "seed": seed,
                    "category": "cap_reached",
                    "reason": f"Candidat admissible non retenu : plafond de {MAX_ALTERNATIVES} alternatives atteint.",
                    "silhouette_distance": min_dist,
                    "normalized_sha256": cand_hash,
                    "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            )
            continue

        card = _card_metrics(prepared, cand_geom, settings, _render_svg(cand_geom, settings))
        band_deltas = [
            round(card["band_metal_ratios"][i] - original_card["band_metal_ratios"][i], 4) for i in range(3)
        ]
        consequences = compute_consequences(original_geom, original_card, cand_geom, card, settings)
        seen_hashes.add(cand_hash)
        retained_motifs.append(cand_motif)
        retained.append(
            {
                "id": cid,
                "label": label,
                "layout": layout,
                "seed": seed,
                "parameters": validated,
                **card,
                "silhouette_distance": min_dist,
                "band_deltas": band_deltas,
                "consequences_vs_original": consequences,
                **({"opening_mode": cand_report["opening_mode"], "opening_zone_metal_mm2": cand_report["opening_zone_metal_mm2"]} if "opening_mode" in cand_report else {}),
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        )

    study_arbitration = _study_arbitration_summary(brief)

    scope_fingerprint = digest(
        {
            "base_revision": revision["id"],
            "panel": panel,
            "settings": project["settings"],
            "brief_sha256": brief_sha,
            "preserved_zones": zones,
            "request": {
                "family": family,
                "base_seed": base_seed,
                "dense_zones": dense_zones,
                "opening_zone": opening_zone,
                "opening_mode": opening_mode,
                "locked_zones": combined_locked,
                "cane_count": cane_count,
            },
        }
    )

    return {
        "schema_version": 1,
        "purpose": "composition_variants_comparison",
        "base_revision": revision["id"],
        "panel": panel,
        "panel_width_mm": width,
        "panel_height_mm": height,
        "thickness_mm": float(settings.thickness_mm),
        "density_kg_m3": float(settings.density_kg_m3),
        "original": original_card,
        "variants": retained,
        "rejected": rejected,
        "tried_count": tried,
        "total_duration_ms": round((time.perf_counter() - t_total0) * 1000.0, 2),
        "dedup_thresholds": {
            "silhouette_min_distance": SILHOUETTE_MIN_DISTANCE,
            "clear_opening_area_tolerance_mm2": CLEAR_OPENING_AREA_TOLERANCE_MM2,
        },
        **({"dense_zone_note": dense_note} if dense_note else {}),
        **({"preserved_zones": zones} if zones else {}),
        **({"study_arbitration": study_arbitration} if study_arbitration else {}),
        "scope_fingerprint": scope_fingerprint,
    }


def _shift_flat_rhythm(flat_spec, factor, seed_delta, dense_shift, settings):
    height = float(settings.panel_height_mm)
    new_step = round(max(60.0, min(height / 2.0, flat_spec["node_step_mm"] * factor)), 2)
    if abs(new_step - flat_spec["node_step_mm"]) < 1.0:
        new_step = round(max(60.0, min(height / 2.0, flat_spec["node_step_mm"] + (24.0 if factor >= 1.0 else -24.0))), 2)
    new_seed = (int(flat_spec["seed"]) + seed_delta) % (2**31 - 1)
    next_spec = dict(flat_spec)
    next_spec["node_step_mm"] = new_step
    next_spec["seed"] = new_seed
    if dense_shift > 0:
        idx = DENSE_BANDS.index(flat_spec["dense_band"])
        next_spec["dense_band"] = DENSE_BANDS[(idx + dense_shift) % len(DENSE_BANDS)]
    return next_spec


def _flat_part(spec, part):
    if "combine" in spec:
        return dict(spec["combine"][part])
    return dict(spec)


def _merge_locked_zones(zones_a, zones_b):
    merged = []
    seen = set()
    for rect in [*(zones_a or []), *(zones_b or [])]:
        key = tuple(round(float(v), 4) for v in rect)
        if key not in seen:
            seen.add(key)
            merged.append([float(v) for v in rect])
    return merged[:16]


def derive_composition_variant(
    root,
    panel,
    *,
    action,
    source_parameters,
    partner_parameters=None,
    keep_band="bottom",
    split_y_ratio=0.5,
    rhythm_step=1,
    preserved_zones=None,
):
    """Read-only B4 derivation ('vary_rhythm') or band combination ('combine_band').

    Reconstructs structural seam joints on combination, re-runs all geometric/brief checks
    and A2 preserved-zone enforcement, and never mutates the project on disk.
    """
    t0 = time.perf_counter()
    if action not in _DERIVE_ACTIONS:
        raise InputError(f"Action de dérivation inconnue : {action}.")

    root, project = projects.load(root)
    revision, folder, report = projects.active(root, project)
    if type(panel) is not int or not 1 <= panel <= len(report["panels"]):
        raise InputError("Panneau inconnu.")
    settings = strict(Settings, project["settings"])
    width, height = float(settings.panel_width_mm), float(settings.panel_height_mm)
    original_geom = wkt.loads((folder / f"panel-{panel:02d}.wkt").read_text())

    prepared = prepare_project_analysis(root, settings, project=project)
    brief = prepared.brief
    brief_sha = file_digest(root / "cutting-brief.json") if brief is not None else None
    zones, preserved_geom = _preserved_rects(preserved_zones, settings)

    source_spec = validate_composition(source_parameters, settings)
    source_geom, source_report = generate_composition(settings, source_spec)
    original_card = _card_metrics(prepared, original_geom, settings, _render_svg(original_geom, settings))
    source_card = _card_metrics(prepared, source_geom, settings, _render_svg(source_geom, settings))

    partner_geom = None
    partner_card = None
    seam_summary = None

    if action == "vary_rhythm":
        if type(rhythm_step) is not int or not 1 <= rhythm_step <= 12:
            raise InputError("Indice de variation du rythme invalide (1 à 12 requis).")
        source_motif = interior_motif(
            source_geom, width, height, source_spec["border_mm"], source_report["bindings_y_mm"], source_spec["binding_width_mm"]
        )
        rot = (rhythm_step - 1) % len(_RHYTHM_SHIFTS)
        extra_seed = ((rhythm_step - 1) // len(_RHYTHM_SHIFTS)) * 97
        ordered_shifts = _RHYTHM_SHIFTS[rot:] + _RHYTHM_SHIFTS[:rot]

        chosen = None
        fallback = None
        errors = []
        for factor, seed_delta, dense_shift in ordered_shifts:
            if "combine" in source_spec:
                cand_params = dict(source_spec)
                cand_params["combine"] = {
                    **source_spec["combine"],
                    "top": _shift_flat_rhythm(source_spec["combine"]["top"], factor, seed_delta + extra_seed, dense_shift, settings),
                    "bottom": _shift_flat_rhythm(source_spec["combine"]["bottom"], factor, seed_delta + extra_seed + 5, dense_shift, settings),
                }
                cand_params["seed"] = (int(source_spec["seed"]) + seed_delta + extra_seed) % (2**31 - 1)
                cand_params["node_step_mm"] = cand_params["combine"]["bottom"]["node_step_mm"]
            else:
                cand_params = _shift_flat_rhythm(source_spec, factor, seed_delta + extra_seed, dense_shift, settings)
            try:
                cand_spec = validate_composition(cand_params, settings)
                cand_geom, cand_report = generate_composition(settings, cand_spec)
                if preserved_geom is not None:
                    check_preserved(original_geom, cand_geom, preserved_geom, "composition")
            except InputError as exc:
                errors.append(str(exc))
                continue
            cand_hash = cand_report["normalized_sha256"]
            if cand_hash == source_report["normalized_sha256"]:
                continue
            cand_motif = interior_motif(
                cand_geom, width, height, cand_spec["border_mm"], cand_report["bindings_y_mm"], cand_spec["binding_width_mm"]
            )
            dist_from_source = translation_aligned_silhouette_distance(source_motif, cand_motif)
            if dist_from_source >= SILHOUETTE_MIN_DISTANCE:
                chosen = (cand_spec, cand_geom, cand_report, cand_motif, dist_from_source)
                break
            if fallback is None or dist_from_source > fallback[4]:
                fallback = (cand_spec, cand_geom, cand_report, cand_motif, dist_from_source)

        picked = chosen or fallback
        if picked is None:
            detail = errors[0] if errors else "aucun rythme distinct n’a satisfait les contraintes."
            raise InputError(f"Impossible de varier le rythme : {detail}")

        derived_spec, derived_geom, derived_report, derived_motif, _ = picked
        cid = f"rhythm-{derived_spec['layout']}-s{derived_spec['seed']}-r{rhythm_step}"
        if "combine" in derived_spec:
            label = f"Combinaison · rythme {rhythm_step} (pas {round(derived_spec['node_step_mm'])} mm)"
        else:
            label = f"{_LAYOUT_LABELS[derived_spec['layout']]} · rythme {rhythm_step} (pas {round(derived_spec['node_step_mm'])} mm)"
    else:
        if partner_parameters is None:
            raise InputError("Épinglez d’abord une variante partenaire pour combiner les deux parties.")
        if keep_band not in _KEEP_BANDS:
            raise InputError("Partie à conserver invalide (« bottom » ou « top » requis).")
        partner_spec = validate_composition(partner_parameters, settings)
        partner_geom, _ = generate_composition(settings, partner_spec)
        partner_card = _card_metrics(prepared, partner_geom, settings, _render_svg(partner_geom, settings))

        if keep_band == "bottom":
            bottom_part_spec = _flat_part(source_spec, "bottom")
            top_part_spec = _flat_part(partner_spec, "top")
            band_desc = "Bas conservé + haut épinglé"
        else:
            top_part_spec = _flat_part(source_spec, "top")
            bottom_part_spec = _flat_part(partner_spec, "bottom")
            band_desc = "Haut conservé + bas épinglé"

        merged_locked = _merge_locked_zones(source_spec.get("locked_zones"), partner_spec.get("locked_zones"))
        check_zone_conflicts(original_geom, preserved_geom, merged_locked)

        combined_params = {
            "family": source_spec["family"],
            "generator_version": 2,
            "seed": source_spec["seed"],
            "layout": source_spec["layout"],
            "cane_count": source_spec["cane_count"],
            "dense_band": source_spec["dense_band"],
            "border_mm": max(source_spec["border_mm"], partner_spec["border_mm"]),
            "binding_heights_ratio": source_spec["binding_heights_ratio"],
            "binding_width_mm": max(source_spec["binding_width_mm"], partner_spec["binding_width_mm"]),
            **({"opening_zone": source_spec["opening_zone"], "opening_mode": source_spec.get("opening_mode", "leafless")} if "opening_zone" in source_spec else {}),
            **({"locked_zones": merged_locked} if merged_locked else {}),
            **({"source_links": source_spec["source_links"]} if "source_links" in source_spec else {}),
            "combine": {
                "top": top_part_spec,
                "bottom": bottom_part_spec,
                "split_y_ratio": split_y_ratio,
            },
        }
        derived_spec = validate_composition(combined_params, settings)
        derived_geom, derived_report = generate_composition(settings, derived_spec)
        if preserved_geom is not None:
            check_preserved(original_geom, derived_geom, preserved_geom, "composition")
        derived_motif = interior_motif(
            derived_geom, width, height, derived_spec["border_mm"], derived_report["bindings_y_mm"], derived_spec["binding_width_mm"]
        )
        split_pct = round(derived_spec["combine"]["split_y_ratio"] * 100)
        cid = f"combine-{keep_band}-{derived_report['normalized_sha256'][:10]}"
        label = f"{band_desc} (raccord {split_pct} %)"

    original_motif = interior_motif(
        original_geom, width, height, derived_spec["border_mm"], derived_report["bindings_y_mm"], derived_spec["binding_width_mm"]
    )
    silhouette_dist = translation_aligned_silhouette_distance(original_motif, derived_motif)
    card = _card_metrics(prepared, derived_geom, settings, _render_svg(derived_geom, settings))
    band_deltas = [
        round(card["band_metal_ratios"][i] - original_card["band_metal_ratios"][i], 4) for i in range(3)
    ]
    consequences_vs_original = compute_consequences(original_geom, original_card, derived_geom, card, settings)
    consequences_vs_source = compute_consequences(source_geom, source_card, derived_geom, card, settings)
    consequences_vs_partner = (
        compute_consequences(partner_geom, partner_card, derived_geom, card, settings)
        if partner_geom is not None and partner_card is not None
        else None
    )

    if action == "combine_band":
        seam_summary = {
            "seam_y_mm": derived_report["seam_y_mm"],
            "seam_width_mm": derived_report["seam_width_mm"],
            "keep_band": keep_band,
            "split_y_ratio": derived_spec["combine"]["split_y_ratio"],
            "pruned_fragments": int(derived_report["pruned_fragments"]),
            "filled_seam_pinholes": int(derived_report["filled_seam_pinholes"]),
            "connected_to_frame": bool(derived_report["connected_to_frame"]),
            "disconnected_finding": "DISCONNECTED_METAL" in card["findings_codes"],
        }

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    variant_card = {
        "id": cid,
        "label": label,
        "layout": derived_spec["layout"],
        "seed": derived_spec["seed"],
        "parameters": derived_spec,
        **card,
        "silhouette_distance": silhouette_dist,
        "band_deltas": band_deltas,
        "consequences_vs_original": consequences_vs_original,
        **({"opening_mode": derived_report["opening_mode"], "opening_zone_metal_mm2": derived_report["opening_zone_metal_mm2"]} if "opening_mode" in derived_report else {}),
        "duration_ms": duration_ms,
    }
    study_arbitration = _study_arbitration_summary(brief)
    scope_fingerprint = digest(
        {
            "base_revision": revision["id"],
            "panel": panel,
            "settings": project["settings"],
            "brief_sha256": brief_sha,
            "preserved_zones": zones,
            "action": action,
            "source_sha256": source_report["normalized_sha256"],
            "derived_sha256": derived_report["normalized_sha256"],
        }
    )
    return {
        "schema_version": 1,
        "purpose": "composition_variant_derivation",
        "action": action,
        "base_revision": revision["id"],
        "panel": panel,
        "panel_width_mm": width,
        "panel_height_mm": height,
        "thickness_mm": float(settings.thickness_mm),
        "density_kg_m3": float(settings.density_kg_m3),
        "variant": variant_card,
        "consequences_vs_source": consequences_vs_source,
        **({"consequences_vs_partner": consequences_vs_partner} if consequences_vs_partner is not None else {}),
        **({"seam_summary": seam_summary} if seam_summary is not None else {}),
        **({"preserved_zones": zones} if zones else {}),
        **({"study_arbitration": study_arbitration} if study_arbitration else {}),
        "scope_fingerprint": scope_fingerprint,
    }
