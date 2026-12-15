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
from .mechanical_case import file_digest, strict, write_json
from .model import InputError, Settings
from .raster import image_metadata, normalized_image
from .svg import read_svg, write_svg

PROVIDERS = ("chatgpt_image", "comfyui", "manual")
ALLOWED_SUFFIXES = (".png", ".jpg", ".jpeg", ".svg")


def _load_retouched_geometry(image_path, settings, workdir, *, threshold=None, black_is_metal=True):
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
        geometry = read_svg(source, settings.panel_width_mm, settings.panel_height_mm, settings.tolerance_mm)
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
        raise InputError(
            f"L'image retouchée mesure {w} × {h} px : ses proportions diffèrent du panneau "
            f"({settings.panel_width_mm:g} × {settings.panel_height_mm:g} mm)."
        )

    raster_source = source
    if pixels["orientation"] != 1:
        raster_source = workdir / "oriented.png"
        with normalized_image(source) as picture:
            picture.save(raster_source)

    mw, mh, used_threshold, _ = conformance.binarize(
        raster_source,
        workdir / "mask.png",
        threshold=threshold,
        black_is_metal=black_is_metal,
    )
    traced_geometry, _, _, tracing = conformance.vectorize_mask(workdir / "mask.png", workdir)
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
                raise InputError("Contours superposés après retouche. Ajustez le masque.")


def _restore_seam(geometry, original, allowed, tolerance):
    """Restore only original metal near an ambiguous mask corner, before strict SVG checks."""
    contacts = list(_svg_contacts(geometry))
    if not contacts:
        return geometry, 0.0
    boundary = allowed.boundary
    if any(point.distance(boundary) > 2e-9 for point in contacts):
        raise InputError("Contours tangents hors du bord du masque. Corrigez le dessin retouché.")
    # Bound the patch by the drawing tolerance, even with a coarse import setting.
    patches = unary_union([point.buffer(min(tolerance, 0.15)) for point in contacts])
    restored = conformance._clean(patches.intersection(allowed).intersection(original))
    repaired = conformance._clean(geometry.union(restored))
    if next(_svg_contacts(repaired), None) is not None:
        raise InputError("Contours encore tangents au bord du masque. Ajustez la zone de retouche.")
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
        raise InputError("La retouche IA ne modifie pas le motif dans la zone autorisée.")

    return composited, {
        "zone_coords": zone_coords,
        "zone_box": zone_box,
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
        with TemporaryDirectory(prefix="acier-ai-retouch-") as scratch:
            retouched_geometry, vectorization = _load_retouched_geometry(
                source,
                settings,
                Path(scratch),
                threshold=threshold,
                black_is_metal=black_is_metal,
            )
            source_sha256 = file_digest(source)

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

        before = cutting_workflow.analyze_project_geometry(root, original_geometry, settings)
        after = cutting_workflow.analyze_project_geometry(root, composited, settings)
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
