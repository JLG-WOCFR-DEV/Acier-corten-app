"""Vector reinsertion outside an AI retouch mask before cutting checks (P1.5).

Keeps exact original vector contours outside the authorised mask zone (and inside
any preserved drawing zones), composites only the AI-retouched shape inside the
mask, optionally restores nominal brief metal (border + reserved zones) inside
the mask, audits all outside-mask drift that was discarded, and archives the
brief, input image, tracing metadata, and retouch result inside the proposal.
"""

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import uuid

from shapely import STRtree, wkt
from shapely.geometry import LineString, box
from shapely.ops import unary_union

from . import conformance, corrections, cutting_workflow, projects
from .geometry import polygons
from .mechanical_case import file_digest, read_json, strict, write_json
from .model import InputError, Settings
from .raster import image_metadata, normalized_image
from .svg import read_svg, write_svg

PROVIDERS = ("chatgpt_image", "comfyui", "manual")
ALLOWED_SUFFIXES = (".png", ".jpg", ".jpeg", ".svg")
_TARGET_MAX_PX = 1600


def _svg_paths(geometry, fill):
    paths = []
    for p in polygons(geometry):
        d = []
        for ring in [p.exterior, *p.interiors]:
            pts = list(ring.coords)
            d.append("M " + " L ".join(f"{x:.6f},{y:.6f}" for x, y in pts[:-1]) + " Z")
        paths.append(f'<path fill="{fill}" fill-rule="evenodd" d="{" ".join(d)}"/>')
    return "".join(paths)


def _template_svg(geometry, settings, *, black_is_metal=True):
    """Strict black/white composition template at nominal panel dimensions."""
    w = float(settings.panel_width_mm)
    h = float(settings.panel_height_mm)
    bg = "white" if black_is_metal else "black"
    fg = "black" if black_is_metal else "white"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}mm" height="{h:g}mm" viewBox="0 0 {w:g} {h:g}">'
        f'<rect width="{w:g}" height="{h:g}" fill="{bg}"/>'
        f"{_svg_paths(geometry, fg)}</svg>"
    )


def _mask_svg(allowed_geometry, settings):
    """Authorised retouch mask: pure white inside editable zone (minus preserved zones), black outside."""
    w = float(settings.panel_width_mm)
    h = float(settings.panel_height_mm)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}mm" height="{h:g}mm" viewBox="0 0 {w:g} {h:g}">'
        f'<rect width="{w:g}" height="{h:g}" fill="black"/>'
        f"{_svg_paths(allowed_geometry, 'white')}</svg>"
    )


def _scale_info(settings, *, vectorization=None, black_is_metal=True):
    w = float(settings.panel_width_mm)
    h = float(settings.panel_height_mm)
    longest = max(w, h)
    rec_px_per_mm = round(_TARGET_MAX_PX / longest, 4) if longest > 0 else 1.0
    rec_w = max(64, int(round(w * rec_px_per_mm)))
    rec_h = max(64, int(round(h * rec_px_per_mm)))
    actual_px = vectorization.get("pixels") if vectorization else None
    actual_px_per_mm = round(actual_px[0] / w, 4) if actual_px and w > 0 else None
    return {
        "width_mm": w,
        "height_mm": h,
        "aspect_ratio": round(w / h, 4),
        "recommended_pixels": [rec_w, rec_h],
        "recommended_px_per_mm": rec_px_per_mm,
        "actual_pixels": actual_px,
        "actual_px_per_mm": actual_px_per_mm,
        "polarity": "black_is_metal" if black_is_metal else "white_is_metal",
    }


def _outbound_disclosure(provider, settings, prompt):
    w = float(settings.panel_width_mm)
    h = float(settings.panel_height_mm)
    stays_local = [
        "Fichier projet et historique de révisions",
        "Zones protégées et contours hors masque",
        "Profil atelier, seuils Oxymax et dossier de fabrication",
        "Noms de dossiers locaux et coordonnées client",
    ]
    offline_note = (
        "Sans modèle local ni accès externe, tous vos paramètres restent conservés "
        "et l’import manuel d’un PNG, JPEG ou SVG fonctionne entièrement hors ligne."
    )
    if provider == "chatgpt_image":
        items = [
            f"Gabarit noir/blanc du panneau ({w:g} × {h:g} mm, sans nom ni chemin local)",
            "Masque blanc/noir de la zone autorisée (les zones protégées restent masquées en noir)",
            f"Consigne saisie ({len(prompt.strip())} caractères)" if prompt.strip() else "Aucune consigne saisie",
        ]
        return {
            "automatic_upload": False,
            "mode": "external_manual",
            "summary": (
                "Aucun envoi automatique n’est effectué par l’application. Si vous transférez manuellement "
                "ces fichiers vers ChatGPT Image, seuls les éléments ci-dessous quittent la machine."
            ),
            "would_leave_machine": items,
            "stays_local": stays_local,
            "offline_fallback_note": offline_note,
        }
    return {
        "automatic_upload": False,
        "mode": "local_manual",
        "summary": (
            "Traitement 100 % local : aucun fichier ne quitte la machine. "
            "Exportez ou utilisez le gabarit et le masque dans votre outil local, puis réimportez la sortie."
        ),
        "would_leave_machine": [],
        "stays_local": stays_local,
        "offline_fallback_note": offline_note,
    }


def prepare_ai_retouch_handoff(
    root,
    panel,
    zone_mm,
    *,
    provider="chatgpt_image",
    prompt="",
    preserved_zones=None,
    black_is_metal=True,
):
    """Read-only B5 preview of template, authorised mask, scale and outbound disclosure.

    Never modifies the project on disk and never performs any outbound network request.
    """
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise InputError("Fournisseur IA inconnu (chatgpt_image, comfyui ou manual requis).", code="schema")
    if prompt is None:
        prompt = ""
    if not isinstance(prompt, str) or len(prompt) > 16_000:
        raise InputError("Prompt de retouche : texte d'au plus 16 000 caractères requis.", code="schema")
    if type(black_is_metal) is not bool:
        raise InputError("black_is_metal : booléen requis.", code="schema")

    root, project = projects.load(root)
    revision, folder, report = projects.active(root, project)
    if type(panel) is not int or not 1 <= panel <= len(report["panels"]):
        raise InputError("Panneau inconnu")
    settings = strict(Settings, project["settings"])
    original_geometry = wkt.loads((folder / f"panel-{panel:02d}.wkt").read_text())

    brief = cutting_workflow.load_project_brief(root)
    reserved_zones = brief["spec"].get("protected_zones") if brief else None
    zone_coords, zone_box = corrections._rect(zone_mm, settings, "zone de retouche IA")
    preserved_coords, preserved = corrections._preserved_rects(preserved_zones, settings)
    corrections.check_zone_conflicts(original_geometry, preserved, reserved_zones)

    allowed = zone_box if preserved is None else conformance._clean(zone_box.difference(preserved))
    if allowed.is_empty or allowed.area <= 1e-6:
        raise InputError(
            "La zone de retouche est entièrement couverte par des zones protégées.",
            code="ai_retouch_empty",
        )

    return {
        "schema_version": 1,
        "purpose": "ai_retouch_handoff_preview",
        "base_revision": revision["id"],
        "panel": panel,
        "provider": provider,
        "composition_scope_note": (
            "Réservé aux changements de composition dans la zone autorisée. "
            "Pour un pont, un congé ou un épaississement local, préférez les corrections géométriques déterministes."
        ),
        "template_svg": _template_svg(original_geometry, settings, black_is_metal=black_is_metal),
        "mask_svg": _mask_svg(allowed, settings),
        "zone_mm": zone_coords,
        "preserved_zones": preserved_coords,
        "allowed_area_mm2": round(float(allowed.area), 2),
        "scale": _scale_info(settings, black_is_metal=black_is_metal),
        "outbound_disclosure": _outbound_disclosure(provider, settings, prompt),
    }


def _check_inverted_raster(original_geometry, retouched_geometry, allowed, settings):
    """Detect full-panel polarity inversion (white metal vs black void) before compositing."""
    bounds = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
    outside = conformance._clean(bounds.difference(allowed))
    if outside.is_empty or outside.area <= 0.2 * bounds.area:
        return
    sym_orig = float(retouched_geometry.symmetric_difference(original_geometry).intersection(outside).area)
    inverted_orig = conformance._clean(bounds.difference(original_geometry))
    sym_inv = float(retouched_geometry.symmetric_difference(inverted_orig).intersection(outside).area)
    if sym_orig > 0.72 * outside.area and sym_inv < 0.28 * outside.area:
        raise InputError(
            "L’image retouchée semble inversée (métal et vide échangés) : "
            "inversez l’option « Noir = métal » puis relancez la réinsertion. Le projet est conservé.",
            code="ai_retouch_inverted",
        )


def verify_archives(root, project):
    """Verify SHA-256 digests of archived AI retouch outputs referenced by project history on reopen."""
    from .review_journal import _safe

    root = Path(root)
    versions = project.get("source_versions") or []
    active_source = project.get("source") or {}
    active_corr = active_source.get("correction")
    results = []
    seen = set()

    for entry in versions:
        corr = entry.get("correction")
        if not corr or corr in seen:
            continue
        has_explicit_archive = bool(entry.get("ai_retouch_archive"))
        archive_rel = entry.get("ai_retouch_archive") or f"proposals/{corr}/ai-retouch/archive.json"
        try:
            archive_file = _safe(root, archive_rel)
        except InputError:
            if not has_explicit_archive:
                continue
            seen.add(corr)
            results.append(
                {
                    "proposal_id": corr,
                    "provider": "manual",
                    "created_utc": "",
                    "source_name": "",
                    "source_sha256": entry.get("ai_retouch_source_sha256"),
                    "geometry_sha256": None,
                    "status": "mismatch",
                    "detail": "Chemin d’archive IA invalide ou hors du projet.",
                    "is_active": corr == active_corr,
                }
            )
            continue

        if not has_explicit_archive and not archive_file.is_file():
            continue
        seen.add(corr)

        if not archive_file.is_file():
            results.append(
                {
                    "proposal_id": corr,
                    "provider": "manual",
                    "created_utc": "",
                    "source_name": "",
                    "source_sha256": entry.get("ai_retouch_source_sha256"),
                    "geometry_sha256": None,
                    "status": "missing",
                    "detail": f"Archive IA introuvable ({archive_rel}).",
                    "is_active": corr == active_corr,
                }
            )
            continue

        try:
            payload = read_json(archive_file)
        except (InputError, OSError, ValueError):
            results.append(
                {
                    "proposal_id": corr,
                    "provider": "manual",
                    "created_utc": "",
                    "source_name": "",
                    "source_sha256": entry.get("ai_retouch_source_sha256"),
                    "geometry_sha256": None,
                    "status": "mismatch",
                    "detail": "Métadonnées d’archive IA (archive.json) illisibles ou corrompues.",
                    "is_active": corr == active_corr,
                }
            )
            continue

        expected_src_sha = payload.get("source_sha256")
        expected_geom_sha = payload.get("geometry_sha256")
        archived_src_name = payload.get("archived_source", "")
        src_file = archive_file.parent / archived_src_name if archived_src_name else None
        geom_file = archive_file.parent.parent / "geometry.wkt"

        problems = []
        if entry.get("ai_retouch_source_sha256") and expected_src_sha != entry["ai_retouch_source_sha256"]:
            problems.append("empreinte source dans archive.json différente de l’historique du projet")
        if src_file is None or not src_file.is_file():
            problems.append("fichier image/SVG archivé introuvable")
        elif expected_src_sha and file_digest(src_file) != expected_src_sha:
            problems.append("empreinte SHA-256 du fichier archivé modifiée")
        if not geom_file.is_file():
            problems.append("géométrie archivée (geometry.wkt) introuvable")
        elif expected_geom_sha and file_digest(geom_file) != expected_geom_sha:
            problems.append("empreinte SHA-256 de geometry.wkt modifiée")
        applied_svg_rel = entry.get("path")
        if applied_svg_rel and entry.get("sha256"):
            try:
                applied_svg = _safe(root, applied_svg_rel)
                if not applied_svg.is_file():
                    problems.append("SVG appliqué introuvable")
                elif file_digest(applied_svg) != entry["sha256"]:
                    problems.append("empreinte SHA-256 du SVG appliqué modifiée")
            except InputError:
                problems.append("chemin du SVG appliqué invalide")

        if not problems:
            status = "verified"
            detail = "Empreintes SHA-256 vérifiées (source IA archivée, géométrie et SVG appliqué)."
        elif all("introuvable" in p for p in problems):
            status = "missing"
            detail = " ; ".join(problems) + "."
        else:
            status = "mismatch"
            detail = " ; ".join(problems) + "."

        results.append(
            {
                "proposal_id": corr,
                "provider": payload.get("provider", "manual"),
                "created_utc": payload.get("created_utc", ""),
                "source_name": payload.get("source_name", ""),
                "source_sha256": expected_src_sha,
                "geometry_sha256": expected_geom_sha,
                "status": status,
                "detail": detail,
                "is_active": corr == active_corr,
            }
        )
    return results


def _outside_zone_mask(zone_norm):
    """Boolean mask of reference pixels strictly outside the retouch zone (2 px safety margin)."""
    x0_n, y0_n, x1_n, y1_n = zone_norm

    def build(height_px, width_px):
        import numpy as np

        mask = np.ones((height_px, width_px), dtype=bool)
        x0 = max(0, int(x0_n * width_px) - 2)
        x1 = min(width_px, int(x1_n * width_px) + 3)
        y0 = max(0, int(y0_n * height_px) - 2)
        y1 = min(height_px, int(y1_n * height_px) + 3)
        mask[y0:y1, x0:x1] = False
        return mask

    return build


def _load_retouched_geometry(
    image_path,
    settings,
    workdir,
    *,
    threshold=None,
    black_is_metal=True,
    target_outside_share=None,
    zone_norm=None,
):
    source = Path(image_path)
    if not source.is_file():
        raise InputError("Fichier retouché introuvable.", code="schema")
    suffix = source.suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise InputError(
            "Format non pris en charge pour la réinsertion : PNG, JPEG ou SVG requis.",
            code="schema",
        )
    if type(black_is_metal) is not bool:
        raise InputError("black_is_metal : booléen requis.", code="schema")
    if threshold is not None and (type(threshold) is not int or not 1 <= threshold <= 254):
        raise InputError("Seuil de binarisation entier de 1 à 254 requis.", code="schema")

    if suffix == ".svg":
        try:
            geometry = read_svg(source, settings.panel_width_mm, settings.panel_height_mm, settings.tolerance_mm)
        except InputError as exc:
            if "tangent" in str(exc).lower() or "croisés" in str(exc).lower():
                raise InputError(str(exc), code="ai_retouch_tangent_seam") from exc
            raise
        return geometry, {
            "format": "svg",
            "threshold": None,
            "black_is_metal": black_is_metal,
            "pixels": None,
            "traced_pixels": None,
            "placement": None,
            "tracing": {"method": "svg_direct"},
        }

    pixels = image_metadata(source)
    w, h = pixels["width"], pixels["height"]
    aspect = settings.panel_width_mm / settings.panel_height_mm
    if abs(w - h * aspect) > max(2.0, 0.05 * max(w, h)):
        rec = _scale_info(settings, black_is_metal=black_is_metal)["recommended_pixels"]
        raise InputError(
            f"L'image retouchée mesure {w} × {h} px : ses proportions diffèrent du panneau "
            f"({settings.panel_width_mm:g} × {settings.panel_height_mm:g} mm ; format conseillé {rec[0]} × {rec[1]} px).",
            code="ai_retouch_aspect",
        )

    raster_source = source
    if pixels["orientation"] != 1:
        raster_source = workdir / "oriented.png"
        with normalized_image(source) as picture:
            picture.save(raster_source)

    try:
        mw, mh, used_threshold, _ = conformance.binarize(
            raster_source,
            workdir / "mask.png",
            threshold=threshold,
            black_is_metal=black_is_metal,
            target_share=target_outside_share,
            reference_mask=_outside_zone_mask(zone_norm) if zone_norm is not None else None,
        )
        traced_geometry, _, _, tracing = conformance.vectorize_mask(workdir / "mask.png", workdir)
    except InputError as exc:
        if exc.code == "raster_invalid":
            raise InputError(
                f"{exc} Ajustez le seuil ou inversez « Noir = métal ».",
                code="ai_retouch_empty",
            ) from exc
        raise
    placed, placement = conformance.fit(
        traced_geometry,
        mw,
        mh,
        {"width_mm": settings.panel_width_mm, "height_mm": settings.panel_height_mm},
    )
    return placed, {
        "format": "raster",
        "threshold": int(used_threshold),
        "black_is_metal": black_is_metal,
        "pixels": [w, h],
        "traced_pixels": [mw, mh],
        "placement": placement,
        "tracing": tracing,
    }


def _svg_contacts(geometry):
    """Point contacts between rings written into the same even-odd SVG path."""
    for part in polygons(geometry):
        if not part.interiors:
            continue
        rings = [part.exterior, *part.interiors]
        # write_svg prints nine decimals. Only round candidate pairs, never the source geometry.
        pairs = STRtree(rings).query(rings, predicate="dwithin", distance=2e-9)
        rounded = {}
        for i, j in pairs.T:
            if i >= j:
                continue
            for index in (i, j):
                if index not in rounded:
                    rounded[index] = LineString([(round(x, 9), round(y, 9)) for x, y in rings[index].coords])
            contact = rounded[i].intersection(rounded[j])
            if contact.is_empty:
                continue
            if contact.geom_type == "Point":
                yield contact
            elif contact.geom_type == "MultiPoint":
                yield from contact.geoms
            else:
                raise InputError("Contours superposés après retouche. Ajustez le masque.", code="ai_retouch_tangent_seam")


def _restore_seam(geometry, original, allowed, tolerance):
    """Restore only original metal near an ambiguous mask corner, before strict SVG checks."""
    contacts = list(_svg_contacts(geometry))
    if not contacts:
        return geometry, 0.0
    boundary = allowed.boundary
    if any(point.distance(boundary) > 2e-9 for point in contacts):
        raise InputError(
            "Contours tangents hors du bord du masque. Corrigez le dessin retouché.",
            code="ai_retouch_tangent_seam",
        )
    # Bound the patch by the drawing tolerance, even with a coarse import setting.
    patches = unary_union([point.buffer(min(tolerance, 0.15)) for point in contacts])
    restored = conformance._clean(patches.intersection(allowed).intersection(original))
    repaired = conformance._clean(geometry.union(restored))
    if next(_svg_contacts(repaired), None) is not None:
        raise InputError(
            "Contours encore tangents au bord du masque. Ajustez la zone de retouche.",
            code="ai_retouch_tangent_seam",
        )
    return repaired, float(repaired.difference(geometry).area)


def reinsert_outside_mask(
    original_geometry,
    retouched_geometry,
    settings,
    zone_mm,
    *,
    preserved_zones=None,
    reserved_zones=None,
    border_mm=None,
    enforce_nominal_metal=True,
    zone_geometry=None,
):
    """Composite retouched geometry inside `zone_mm` while keeping exact original contours outside.

    `zone_geometry` replaces the rectangle by any polygonal zone in panel millimetres (for example the
    white area of a retouch mask); `zone_mm` must then be None.
    """
    if zone_geometry is None:
        zone_coords, zone_box = corrections._rect(zone_mm, settings, "zone de retouche IA")
    else:
        if zone_mm is not None:
            raise InputError("Zone de retouche : rectangle ou polygone, pas les deux.", code="schema")
        panel = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
        zone_coords, zone_box = None, conformance._clean(zone_geometry.intersection(panel))
        if zone_box.is_empty or zone_box.area <= 1e-6:
            raise InputError("La zone de retouche polygonale est vide dans le panneau.")
    preserved_coords, preserved = corrections._preserved_rects(preserved_zones, settings)
    corrections.check_zone_conflicts(original_geometry, preserved, reserved_zones)

    bounds = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
    # Polygon-only intermediates: touching edges otherwise leave line pieces that break later overlays.
    allowed = zone_box if preserved is None else conformance._clean(zone_box.difference(preserved))
    if allowed.is_empty or allowed.area <= 1e-6:
        raise InputError("La zone de retouche est entièrement couverte par des zones protégées.")

    discarded_outside_drift_mm2 = float(
        retouched_geometry.symmetric_difference(original_geometry).difference(allowed).area
    )

    outside_original = conformance._clean(original_geometry.difference(allowed))
    inside_retouched = conformance._clean(retouched_geometry.intersection(allowed))
    composited = conformance._clean(unary_union([outside_original, inside_retouched]).intersection(bounds))

    nominal_restored_mm2 = 0.0
    if enforce_nominal_metal and (border_mm is not None or reserved_zones):
        nominal_parts = []
        if border_mm is not None:
            nominal_parts.append(cutting_workflow.metal_frame(settings.panel_width_mm, settings.panel_height_mm, border_mm))
        for zone in reserved_zones or []:
            nominal_parts.append(cutting_workflow.reserved_rectangle(zone))
        if nominal_parts:
            restore = conformance._clean(unary_union(nominal_parts).intersection(allowed))
            nominal_restored_mm2 = float(restore.difference(composited).area)
            if nominal_restored_mm2 > 1e-6:
                composited = unary_union([composited, restore]).intersection(bounds)

    composited = conformance._clean(composited)
    if composited.is_empty or not composited.is_valid:
        raise InputError("Géométrie recomposée invalide.")

    composited, seam_restored_mm2 = _restore_seam(
        composited, original_geometry, allowed, settings.tolerance_mm
    )
    outside_change = float(composited.symmetric_difference(original_geometry).difference(zone_box).area)
    if outside_change > 1e-6:
        raise InputError("La réinsertion hors zone modifierait les contours en dehors du masque autorisé.")
    preserved_change = (
        float(composited.symmetric_difference(original_geometry).intersection(preserved).area)
        if preserved is not None
        else 0.0
    )
    if preserved_change > 1e-6:
        raise InputError("La réinsertion modifierait une zone de dessin protégée.")

    difference = float(composited.symmetric_difference(original_geometry).area)
    if difference <= 1e-8:
        raise InputError(
            "La retouche IA ne modifie pas le motif dans la zone autorisée.",
            code="ai_retouch_empty",
        )

    return composited, {
        "zone_coords": zone_coords,
        "zone_box": zone_box,
        "allowed": allowed,
        "preserved_coords": preserved_coords,
        "preserved": preserved,
        "discarded_outside_drift_mm2": discarded_outside_drift_mm2,
        "nominal_restored_mm2": nominal_restored_mm2,
        "seam_restored_mm2": seam_restored_mm2,
        "outside_change_mm2": outside_change,
        "preserved_change_mm2": preserved_change,
        "difference_area_mm2": difference,
    }


def propose_ai_retouch(
    root,
    panel,
    image_path,
    zone_mm,
    *,
    prompt="",
    provider="manual",
    threshold=None,
    black_is_metal=True,
    preserved_zones=None,
    enforce_nominal_metal=True,
    reject_if_aggravated=False,
):
    """Vectorize an AI-retouched image, reinsert exact original contours outside `zone_mm`,
    run full project geometry checks, archive provenance, and persist an unapplied proposal."""
    if not isinstance(provider, str) or provider not in PROVIDERS:
        raise InputError("Fournisseur IA inconnu (chatgpt_image, comfyui ou manual requis).", code="schema")
    if prompt is None:
        prompt = ""
    if not isinstance(prompt, str) or len(prompt) > 16_000:
        raise InputError("Prompt de retouche : texte d'au plus 16 000 caractères requis.", code="schema")
    if type(enforce_nominal_metal) is not bool:
        raise InputError("enforce_nominal_metal : booléen requis.", code="schema")
    if type(reject_if_aggravated) is not bool:
        raise InputError("reject_if_aggravated : booléen requis.", code="schema")

    with projects.project_writer(root):
        root, project = projects.load(root)
        revision, folder, report = projects.active(root, project)
        if type(panel) is not int or not 1 <= panel <= len(report["panels"]):
            raise InputError("Panneau inconnu")
        settings = strict(Settings, project["settings"])
        original_geometry = wkt.loads((folder / f"panel-{panel:02d}.wkt").read_text())

        brief = cutting_workflow.load_project_brief(root)
        reserved_zones = brief["spec"].get("protected_zones") if brief else None
        border_mm = brief["spec"].get("border_mm") if brief else None
        brief_path = projects.local_file(root, "cutting-brief.json")
        brief_sha256 = file_digest(brief_path) if brief and brief_path.is_file() else None

        source = Path(image_path)
        target_outside_share = None
        zone_norm = None
        if threshold is None and source.suffix.lower() != ".svg":
            zone_coords, cal_zone_box = corrections._rect(zone_mm, settings, "zone de retouche IA")
            bounds = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
            outside_area = bounds.difference(cal_zone_box).area
            if outside_area > 0.1 * bounds.area:
                target_outside_share = original_geometry.difference(cal_zone_box).area / outside_area
                x0, y0, zw, zh = zone_coords
                zone_norm = (
                    x0 / settings.panel_width_mm,
                    y0 / settings.panel_height_mm,
                    (x0 + zw) / settings.panel_width_mm,
                    (y0 + zh) / settings.panel_height_mm,
                )
        with TemporaryDirectory(prefix="acier-ai-retouch-") as scratch:
            retouched_geometry, vectorization = _load_retouched_geometry(
                source,
                settings,
                Path(scratch),
                threshold=threshold,
                black_is_metal=black_is_metal,
                target_outside_share=target_outside_share,
                zone_norm=zone_norm,
            )
            source_sha256 = file_digest(source)

        if retouched_geometry.is_empty or retouched_geometry.area <= 1e-6:
            raise InputError(
                "L’image retouchée ne contient aucun métal après binarisation : ajustez le seuil ou inversez « Noir = métal ».",
                code="ai_retouch_empty",
            )
        if vectorization["format"] == "raster":
            _, preview_zone_box = corrections._rect(zone_mm, settings, "zone de retouche IA")
            _, preview_preserved = corrections._preserved_rects(preserved_zones, settings)
            preview_allowed = (
                preview_zone_box
                if preview_preserved is None
                else conformance._clean(preview_zone_box.difference(preview_preserved))
            )
            _check_inverted_raster(original_geometry, retouched_geometry, preview_allowed, settings)

        composited, info = reinsert_outside_mask(
            original_geometry,
            retouched_geometry,
            settings,
            zone_mm,
            preserved_zones=preserved_zones,
            reserved_zones=reserved_zones,
            border_mm=border_mm,
            enforce_nominal_metal=enforce_nominal_metal,
        )

        prepared = cutting_workflow.prepare_project_analysis(root, settings, project=project, brief=brief)
        before = prepared.analyze(original_geometry)
        after = prepared.analyze(composited)
        summary = corrections._junction_summary(
            before,
            after,
            info["zone_box"],
            original_geometry,
            composited,
            info["preserved"],
        )
        # Enforce full symmetric outside-zone delta so both additions and removals count.
        summary["outside_zone_change_mm2"] = info["outside_change_mm2"]

        if reject_if_aggravated and summary["aggravates_target"]:
            raise InputError(
                "La retouche IA aggrave le défaut dans la zone ciblée ; l’original est conservé."
            )

        from .review_journal import _safe

        identifier = "proposal-" + uuid.uuid4().hex[:12]
        dest = _safe(root, "proposals/" + identifier)
        archive_dir = dest / "ai-retouch"
        archive_dir.mkdir(parents=True)

        (dest / "geometry.wkt").write_text(composited.wkt)
        write_svg(dest / "preview.svg", composited, settings.panel_width_mm, settings.panel_height_mm)
        archived_source = archive_dir / ("source" + source.suffix.lower())
        shutil.copyfile(source, archived_source)
        template_svg = _template_svg(original_geometry, settings, black_is_metal=black_is_metal)
        mask_svg = _mask_svg(info["allowed"], settings)
        (archive_dir / "template.svg").write_text(template_svg, encoding="utf8")
        (archive_dir / "mask.svg").write_text(mask_svg, encoding="utf8")
        scale_info = _scale_info(settings, vectorization=vectorization, black_is_metal=black_is_metal)

        geometry_sha256 = file_digest(dest / "geometry.wkt")
        parameters = {
            "zone_mm": info["zone_coords"],
            "source_sha256": source_sha256,
            "provider": provider,
            "black_is_metal": black_is_metal,
            "enforce_nominal_metal": enforce_nominal_metal,
            "reject_if_aggravated": reject_if_aggravated,
            **({"threshold": vectorization["threshold"]} if vectorization["threshold"] is not None else {}),
            **({"preserved_zones": info["preserved_coords"]} if info["preserved_coords"] else {}),
        }
        archive_payload = {
            "schema_version": 1,
            "created_utc": projects.stamp(),
            "provider": provider,
            "prompt": prompt,
            "brief_sha256": brief_sha256,
            "source_name": source.name,
            "source_sha256": source_sha256,
            "archived_source": archived_source.name,
            "template_sha256": file_digest(archive_dir / "template.svg"),
            "mask_sha256": file_digest(archive_dir / "mask.svg"),
            "scale": scale_info,
            "zone_mm": info["zone_coords"],
            "preserved_zones": info["preserved_coords"],
            "enforce_nominal_metal": enforce_nominal_metal,
            "vectorization": vectorization,
            "discarded_outside_drift_mm2": info["discarded_outside_drift_mm2"],
            "nominal_restored_mm2": info["nominal_restored_mm2"],
            "seam_restored_mm2": info["seam_restored_mm2"],
            "junction_summary": summary,
            "base_revision": revision["id"],
            "base_source_sha256": project["source"]["sha256"],
            "geometry_sha256": geometry_sha256,
        }
        write_json(archive_dir / "archive.json", archive_payload)

        retouch_archive = {
            "archive_path": f"proposals/{identifier}/ai-retouch/archive.json",
            "source_sha256": source_sha256,
            "brief_sha256": brief_sha256,
            "provider": provider,
            "discarded_outside_drift_mm2": info["discarded_outside_drift_mm2"],
            "nominal_restored_mm2": info["nominal_restored_mm2"],
            "seam_restored_mm2": info["seam_restored_mm2"],
            "tracing_threshold": vectorization["threshold"],
            "pixels": vectorization["pixels"],
            "traced_pixels": vectorization["traced_pixels"],
            "template_svg": template_svg,
            "mask_svg": mask_svg,
            "scale": scale_info,
        }
        data = {
            "schema_version": 1,
            "id": identifier,
            "base_revision": revision["id"],
            "base_source_sha256": project["source"]["sha256"],
            "change_metrics": corrections.change_metrics(original_geometry, composited),
            "panel": panel,
            "operation": "ai_retouch",
            "parameters": parameters,
            "difference_area_mm2": info["difference_area_mm2"],
            "added_metal_mm2": float(composited.difference(original_geometry).area),
            "removed_metal_mm2": float(original_geometry.difference(composited).area),
            "before": before,
            "after": after,
            "geometry_sha256": geometry_sha256,
            "junction_summary": summary,
            "retouch_archive": retouch_archive,
            "purpose": "proposal_only_not_applied",
        }
        write_json(dest / "proposal.json", data)
        return {
            **data,
            "preview_svg": (dest / "preview.svg").read_text(),
            **corrections.difference_layers(original_geometry, composited, settings),
        }
