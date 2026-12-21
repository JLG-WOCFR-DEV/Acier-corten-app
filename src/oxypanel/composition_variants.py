"""Roadmap B3: bounded local composition variants with silhouette deduplication and A2 protection.

Generates up to 9 deterministic candidates (3 layouts x 3 seeds), deduplicates by exact
fingerprint then translation-aligned interior silhouette distance, verifies A2 protected
drawing zones and B2 locked/opening rules, and returns the fixed witness plus at most 2
distinct alternatives — without writing to the project.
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
    LAYOUTS,
    _band_metal_ratios,
    generate_bamboo_composition,
    validate_composition,
)
from .corrections import _preserved_rects, check_preserved, check_zone_conflicts
from .cutting_workflow import analyze_project_geometry, load_project_brief
from .geometry import polygons
from .mechanical_case import digest, file_digest, strict
from .model import InputError, Settings
from .svg import write_svg

SILHOUETTE_MIN_DISTANCE = 0.08
MAX_CANDIDATES = 9
MAX_ALTERNATIVES = 2
SEED_OFFSETS = (0, 17, 37)

_LAYOUT_LABELS = {
    "offcenter_grove": "Bosquet décentré",
    "vertical_curtain": "Rideau vertical",
    "diagonal_opening": "Ouverture diagonale",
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


def _card_metrics(root, geometry, settings, svg_text):
    analysis = analyze_project_geometry(root, geometry, settings)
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
    if family != "bamboo":
        raise InputError(f"Famille non prise en charge pour B3 : {family}.")
    if type(base_seed) is not int or not 0 <= base_seed <= 2**31 - 1 - max(SEED_OFFSETS):
        raise InputError("Graine de base invalide.")

    root, project = projects.load(root)
    revision, folder, report = projects.active(root, project)
    if type(panel) is not int or not 1 <= panel <= len(report["panels"]):
        raise InputError("Panneau inconnu.")
    settings = strict(Settings, project["settings"])
    original_geom = wkt.loads((folder / f"panel-{panel:02d}.wkt").read_text())

    brief = load_project_brief(root)
    brief_sha = file_digest(root / "cutting-brief.json") if brief is not None else None
    brief_reserved = (brief["spec"].get("protected_zones") or []) if brief else []
    combined_locked = list(locked_zones or []) or list(brief_reserved)

    zones, preserved_geom = _preserved_rects(preserved_zones, settings)
    check_zone_conflicts(original_geom, preserved_geom, combined_locked)

    dense_band, dense_note = map_brief_dense_zones(dense_zones)
    gen_version = 2 if opening_mode == "clear" else 1

    # Witness card (fixed original panel).
    original_card = _card_metrics(root, original_geom, settings, _render_svg(original_geom, settings))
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
        for layout in LAYOUTS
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
            cand_geom, cand_report = generate_bamboo_composition(settings, validated)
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

        card = _card_metrics(root, cand_geom, settings, _render_svg(cand_geom, settings))
        band_deltas = [
            round(card["band_metal_ratios"][i] - original_card["band_metal_ratios"][i], 4) for i in range(3)
        ]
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
                **({"opening_mode": cand_report["opening_mode"], "opening_zone_metal_mm2": cand_report["opening_zone_metal_mm2"]} if "opening_mode" in cand_report else {}),
                "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        )

    study_arbitration = None
    if brief and isinstance(brief.get("arbitration"), dict):
        arb = brief["arbitration"]
        if arb.get("choice") == "explore_study":
            study_arbitration = {
                "choice": "explore_study",
                "author": arb.get("author", ""),
                "reason": arb.get("reason", ""),
                "max_open_percent": (arb.get("rule_reference") or {}).get("max_open_percent"),
            }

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
