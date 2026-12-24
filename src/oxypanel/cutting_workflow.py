"""Local preflight for generated SVGs, using the same parser and geometry checks as projects."""
from dataclasses import asdict
import copy
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
import math
import re

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException
from shapely.geometry import box
from shapely.ops import unary_union

from . import drafts, projects, verdict
from .geometry import analysis_cache_stats, analysis_rules, analyze, finding
from .mechanical_case import Material, digest, file_digest, read_json, strict, write_json
from .model import InputError, Settings
from .svg import read_svg, write_svg

MAX_SVG_BYTES = 300_000
SPEC_KEYS = {'width_mm', 'height_mm', 'thickness_mm', 'bridge_mm', 'hole_mm',
             'border_mm', 'tolerance_mm', 'process', 'material', 'supplier'}


def metal_frame(width, height, border):
    panel = box(0, 0, width, height)
    if 2 * border >= min(width, height):
        return panel
    return panel.difference(box(border, border, width - border, height - border))


def reserved_rectangle(zone):
    x, y, width, height = zone
    return box(x, y, x + width, y + height)


def required_metal(spec):
    """Nominal metal from the brief, in the top-left coordinate system of the drawing."""
    frame = metal_frame(spec["width_mm"], spec["height_mm"], spec["border_mm"])
    return unary_union([frame, *(reserved_rectangle(zone) for zone in spec.get("protected_zones", []))])


def check_border(geometry, settings, border):
    missing = metal_frame(settings.panel_width_mm, settings.panel_height_mm, border).difference(geometry).area
    if missing <= 1e-6:
        return []
    return [finding('BORDER_INTERRUPTED', 'warning',
                    f'La bordure continue de {border:g} mm demandée dans le brief n’est pas conservée partout.',
                    required_border_mm=border, missing_metal_mm2=missing)]


def check_protected_zones(geometry, spec):
    findings = []
    for zone in spec.get("protected_zones", []):
        missing = reserved_rectangle(zone).difference(geometry)
        if missing.area > 1e-6:
            point = missing.representative_point()
            findings.append(finding("PROTECTED_ZONE_CUT", "error", "Une zone de métal réservée est entamée.",
                                    (point.x, point.y), required_zone_mm=zone, missing_metal_mm2=missing.area))
    return findings


ARBITRATION_KEYS = frozenset((
    'schema_version', 'code', 'choice', 'author', 'reason',
    'decided_utc', 'before', 'after', 'unit', 'rule_reference', 'scope_key',
))
ARBITRATION_VALUE_KEYS = frozenset(('target_percent', 'tolerance_points', 'min_open_percent'))
ARBITRATION_RULE_KEYS = frozenset(('rule', 'status', 'max_open_percent', 'source'))


def _finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate_arbitration(value):
    """Fail-closed validation of a D11 brief contradiction arbitration record."""
    from datetime import datetime

    if not isinstance(value, dict) or set(value) != ARBITRATION_KEYS:
        raise InputError("Arbitrage du brief incomplet ou inconnu ; fichier conservé.")
    if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise InputError("Version d’arbitrage du brief non prise en charge ; fichier conservé.")
    if value.get("code") != "open_area_conflict":
        raise InputError("Code d’arbitrage du brief inconnu ; fichier conservé.")
    if value.get("choice") not in ("adjust_target", "explore_study"):
        raise InputError("Choix d’arbitrage du brief invalide ; fichier conservé.")
    author = value.get("author")
    if not isinstance(author, str) or not author.strip() or len(author) > 120 or any(ord(c) < 32 for c in author):
        raise InputError("Auteur de l’arbitrage du brief requis (120 caractères maximum).")
    reason = value.get("reason")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 1000:
        raise InputError("Motif de l’arbitrage du brief requis (1 000 caractères maximum).")
    decided = value.get("decided_utc")
    if not isinstance(decided, str) or not decided.strip() or len(decided) > 64:
        raise InputError("Date d’arbitrage du brief invalide.")
    try:
        datetime.fromisoformat(decided.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InputError("Date d’arbitrage du brief invalide.") from exc
    if value.get("unit") != "%":
        raise InputError("Unité d’arbitrage du brief invalide.")
    for side in ("before", "after"):
        block = value.get(side)
        if not isinstance(block, dict) or set(block) != ARBITRATION_VALUE_KEYS:
            raise InputError("Valeurs avant/après d’arbitrage du brief invalides.")
        t, tol, mo = block["target_percent"], block["tolerance_points"], block["min_open_percent"]
        if not (_finite_number(t) and 0 < t < 100 and _finite_number(tol) and 0 < tol <= 25
                and _finite_number(mo) and 0 <= mo <= 100):
            raise InputError("Valeurs numériques d’arbitrage du brief hors intervalle.")
    rule_ref = value.get("rule_reference")
    if not isinstance(rule_ref, dict) or set(rule_ref) != ARBITRATION_RULE_KEYS:
        raise InputError("Référence de règle d’arbitrage du brief invalide.")
    if (rule_ref["rule"] != "open_area" or rule_ref["status"] not in ("provisional", "confirmed")
            or not (_finite_number(rule_ref["max_open_percent"]) and 0 < rule_ref["max_open_percent"] < 100)
            or not isinstance(rule_ref["source"], str) or not rule_ref["source"].strip()
            or len(rule_ref["source"]) > 200):
        raise InputError("Référence de règle d’arbitrage du brief invalide.")
    scope_key = value.get("scope_key")
    if not isinstance(scope_key, str) or not scope_key.strip() or len(scope_key) > 300:
        raise InputError("Portée d’arbitrage du brief invalide.")
    return {
        "schema_version": 1,
        "code": value["code"],
        "choice": value["choice"],
        "author": author.strip(),
        "reason": reason.strip(),
        "decided_utc": decided.strip(),
        "before": {k: float(value["before"][k]) for k in ARBITRATION_VALUE_KEYS},
        "after": {k: float(value["after"][k]) for k in ARBITRATION_VALUE_KEYS},
        "unit": "%",
        "rule_reference": {
            "rule": "open_area",
            "status": rule_ref["status"],
            "max_open_percent": float(rule_ref["max_open_percent"]),
            "source": rule_ref["source"].strip(),
        },
        "scope_key": scope_key.strip(),
    }


def load_project_brief(root):
    brief_path = projects.local_file(root, 'cutting-brief.json')
    if not brief_path.exists():
        return None
    if brief_path.stat().st_size > 500_000:
        raise InputError('Brief de découpe trop volumineux ; fichier conservé.')
    brief = read_json(brief_path)
    if (not isinstance(brief, dict) or brief.get('schema_version') != 1
            or brief.get('kind') != 'CuttingBrief'):
        raise InputError('Brief de découpe incompatible ; fichier conservé.')
    validate_spec(brief.get('spec'))
    if not isinstance(brief.get('prompt'),str) or not brief['prompt'].strip() or len(brief['prompt'])>100_000:
        raise InputError('Prompt du brief illisible ; fichier conservé.')
    description=brief.get('description','')
    if not isinstance(description,str) or len(description)>2000:
        raise InputError('Description du brief illisible ; fichier conservé.')
    if "image_mask" in brief:
        mask = brief["image_mask"]
        if (not isinstance(mask, dict) or type(mask.get("target_percent")) not in (float, int)
                or not 0 < mask["target_percent"] < 100 or type(mask.get("tolerance_points")) not in (float, int)
                or not 0 < mask["tolerance_points"] <= 25):
            raise InputError("Cible du masque PNG illisible ; fichier conservé.")
    if "arbitration" in brief:
        validate_arbitration(brief["arbitration"])
    return brief


def solid_reserves(root):
    """Solid metal asked for by the brief, for display over the plan. None without a readable brief."""
    try:
        brief = load_project_brief(root)
    except (InputError, OSError, ValueError, KeyError, TypeError):
        return None
    if brief is None:
        return None
    return {'border_mm': brief['spec']['border_mm'], 'zones': brief['spec'].get('protected_zones', [])}


def brief_findings(geometry, settings, brief):
    spec=brief['spec']
    changed=any(getattr(settings,key)!=spec[value] for key,value in
                [('panel_width_mm','width_mm'),('panel_height_mm','height_mm'),
                 ('thickness_mm','thickness_mm'),('ligament_alert_mm','bridge_mm'),
                 ('hole_alert_mm','hole_mm'),('tolerance_mm','tolerance_mm')]) or settings.panels!=1
    findings=check_border(geometry,settings,spec['border_mm']) + check_protected_zones(geometry,spec)
    if "image_mask" in brief:
        mask = brief["image_mask"]
        percent = 100 * geometry.area / (settings.panel_width_mm * settings.panel_height_mm)
        target, tolerance = mask["target_percent"], mask["tolerance_points"]
        if abs(percent - target) > tolerance + 1e-8:
            findings.append(finding("MASK_OCCLUSION", "warning",
                f"Le métal occupe {percent:.1f} % du panneau pour une cible de {target:g} ± {tolerance:g} points.",
                metal_percent=percent, target_percent=target, tolerance_points=tolerance))
    if changed:
        findings.append(finding('BRIEF_SETTINGS_CHANGED','warning',
            'Les réglages diffèrent du brief ChatGPT enregistré. Actualisez le brief et faites revoir ces valeurs par l’atelier.'))
    return findings


class PreparedProjectAnalysis:
    """Roadmap C2: immutable project inputs prepared once under a locked revision.

    Reuses the 16-entry geometry analysis cache with a strict project-scoped key so no
    response is ever borrowed from another project, while counting hits, misses and
    distinct keys for this session.
    """

    def __init__(self, root, settings, *, project, brief, rules, context_key):
        self.root = Path(root).resolve()
        self.settings = settings
        self.project = project
        self.brief = brief
        self.rules = rules
        self.context_key = context_key
        self._hits = 0
        self._misses = 0
        self._distinct_keys = set()

    def stats(self):
        return {
            "hits": self._hits,
            "misses": self._misses,
            "distinct_keys": len(self._distinct_keys),
            "context_key": self.context_key,
            "global_cache": analysis_cache_stats(),
        }

    def analyze(self, geometry, *, force_recalculate=False):
        before = analysis_cache_stats()
        result = analyze(
            geometry,
            self.settings,
            copy.deepcopy(self.rules),
            scope=self.context_key,
            force_recalculate=force_recalculate,
        )
        if not force_recalculate:
            after = analysis_cache_stats()
            if after["hits"] > before["hits"]:
                self._hits += 1
            elif after["misses"] > before["misses"]:
                self._misses += 1
            self._distinct_keys.add((self.context_key, geometry.wkb))
        if self.brief:
            if result["rules"].get("brief_profile_changed"):
                result["findings"].append(
                    finding(
                        "BRIEF_SETTINGS_CHANGED",
                        "warning",
                        "Le profil atelier a changé depuis le brief. Revoir la référence et les règles de découpe.",
                    )
                )
            result["findings"].extend(brief_findings(geometry, self.settings, self.brief))
            if any(f["severity"] == "error" for f in result["findings"]):
                result["geometry_status"] = "rejected"
            elif result["findings"]:
                result["geometry_status"] = "review_required"
            verdict.attach(result, (self.settings.panel_width_mm, self.settings.panel_height_mm))
        return result


def prepare_project_analysis(root, settings=None, *, project=None, brief=None):
    """Load project, brief, workshop profile, material and site once and build immutable rules."""
    from . import workshop_profile

    root_path = Path(root).resolve()
    if project is None and (root_path / "project.json").exists():
        root_path, project = projects.load(root_path)
    if settings is None:
        if project is None:
            raise InputError("Réglages requis hors d’un projet.")
        settings = strict(Settings, project["settings"])
    if brief is None:
        brief = load_project_brief(root_path)

    profile = workshop_profile.load(root_path)["profile"]
    material = strict(Material, project["mechanical"]["material"]) if project is not None else None
    site = project.get("site") if project is not None else None

    rules = analysis_rules(
        settings,
        workshop=profile,
        brief=brief["spec"] if brief else None,
        material=material,
        site=site,
    )
    source_sha = (project.get("source") or {}).get("sha256") if project is not None else None
    if brief and "image_mask" in brief and project is not None:
        placement = brief["image_mask"].get("placement")
        scale = placement.get("scale_mm_per_px") if isinstance(placement, dict) else None
        if (
            source_sha == brief.get("source_sha256")
            and isinstance(scale, list)
            and len(scale) == 2
            and all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in scale)
            and settings.width_mm == brief["spec"]["width_mm"]
            and settings.panel_height_mm == brief["spec"]["height_mm"]
        ):
            rules["source_mm_per_pixel"] = max(scale)
    if profile.get("stock") and project is not None:
        rules["stock_geometry"] = workshop_profile.stock_bindings(project)
    if brief and brief.get("workshop_sha256") and brief["workshop_sha256"] not in (
        workshop_profile.digest(profile),
        workshop_profile.brief_signature(profile),
    ):
        rules["brief_profile_changed"] = True

    # Project-scoped context key covers every input affecting analysis, ensuring zero cross-project sharing.
    context_key = digest(
        {
            "root": str(root_path),
            "active_revision": project.get("active_revision") if project is not None else None,
            "source_sha256": source_sha,
            "settings": asdict(settings),
            "site": site,
            "profile_sha256": workshop_profile.digest(profile),
            "material": material.to_dict() if material is not None else None,
            "stock_reference": (brief["spec"].get("stock_reference") if brief else None),
            "stock_geometry": rules.get("stock_geometry"),
            "raster": project.get("raster") if project is not None else None,
            "source_mm_per_pixel": rules.get("source_mm_per_pixel"),
            "brief": brief,
        }
    )
    return PreparedProjectAnalysis(
        root_path,
        settings,
        project=project,
        brief=brief,
        rules=rules,
        context_key=context_key,
    )


def project_rules(root, settings):
    """Thresholds from the workshop profile measurements, else the brief, else settings,
    with the project material and site that the stiffness indicators use and cite."""
    return prepare_project_analysis(root, settings).rules


def analyze_project_geometry(root, geometry, settings, *, prepared=None, force_recalculate=False):
    """Use the same brief requirements in transient previews and applied revisions."""
    ctx = prepared if prepared is not None else prepare_project_analysis(root, settings)
    return ctx.analyze(geometry, force_recalculate=force_recalculate)


def apply_project_brief(root, folder, project):
    """Keep the extra border requirement visible after import, reanalysis and correction."""
    brief=load_project_brief(root)
    if brief is None:
        return
    brief_path=projects.local_file(root,'cutting-brief.json')
    from shapely import wkt
    from .report import write_html
    settings = Settings(**project['settings'])
    report = read_json(folder/'report.json')
    spec = brief['spec']
    report['cutting_brief'] = {'sha256': file_digest(brief_path), 'supplier': spec['supplier'],
                              'process': spec['process'], 'border_mm': spec['border_mm']}
    for panel in report['panels']:
        geometry = wkt.loads((folder/f'panel-{panel["index"]:02d}.wkt').read_text())
        if panel.get('rules', {}).get('brief_profile_changed'):
            panel['findings'].append(finding('BRIEF_SETTINGS_CHANGED', 'warning', 'Le profil atelier a changé depuis le brief. Revoir la référence et les règles de découpe.'))
        panel['findings'].extend(brief_findings(geometry, settings, brief))
        if any(f['severity']=='error' for f in panel['findings']):
            panel['geometry_status']='rejected'
        elif panel['findings']:
            panel['geometry_status'] = 'review_required'
        verdict.attach(panel, (settings.panel_width_mm, settings.panel_height_mm))
    report['verdict'] = verdict.combine([panel['verdict'] for panel in report['panels']])
    write_json(folder/'report.json', report)
    write_html(folder/'report.html', report, [(folder/f'panel-{p["index"]:02d}.svg').read_text() for p in report['panels']])


def validate_spec(spec):
    if not isinstance(spec, dict) or set(spec) - {"stock_reference","protected_zones"} != SPEC_KEYS:
        raise InputError('Paramètres de découpe incomplets ou inconnus.')
    if "stock_reference" in spec and (not isinstance(spec["stock_reference"], str) or not 0 < len(spec["stock_reference"]) <= 120):
        raise InputError("Référence de tôle incompatible.")
    for key in SPEC_KEYS - {'process', 'material', 'supplier'}:
        value = spec[key]
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise InputError(f'{key} : nombre positif requis.')
    if not isinstance(spec['process'], str) or spec['process'] not in ('laser', 'plasma', 'to_confirm'):
        raise InputError('Procédé de découpe inconnu.')
    if not isinstance(spec['material'], str) or not spec['material'].strip() or len(spec['material']) > 120:
        raise InputError('Matière : texte requis, au plus 120 caractères.')
    if not isinstance(spec['supplier'], str) or not spec['supplier'].strip() or len(spec['supplier']) > 120:
        raise InputError('Atelier : texte requis, au plus 120 caractères.')
    if max(spec['border_mm'], spec['bridge_mm'], spec['hole_mm']) * 2 >= min(spec['width_mm'], spec['height_mm']):
        raise InputError('Les ponts, ouvertures et bordures doivent laisser de la place au motif.')
    zones = spec.get("protected_zones", [])
    if not isinstance(zones, list) or len(zones)>16:
        raise InputError("Le brief accepte jusqu’à 16 rectangles de métal réservés.")
    for zone in zones:
        if (not isinstance(zone,list) or len(zone)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in zone)
                or min(zone[:2])<0 or min(zone[2:])<=0 or zone[0]+zone[2]>spec["width_mm"] or zone[1]+zone[3]>spec["height_mm"]):
            raise InputError("Rectangle réservé hors panneau ou illisible.")
    settings = Settings(panel_width_mm=spec['width_mm'], panel_height_mm=spec['height_mm'],
                        thickness_mm=spec['thickness_mm'], ligament_alert_mm=spec['bridge_mm'],
                        hole_alert_mm=spec['hole_mm'], tolerance_mm=spec['tolerance_mm'],
                        profile_name='Brief ChatGPT — seuils à confirmer avec l’atelier')
    return settings


def svg_text(value):
    if not isinstance(value, str) or not value.strip():
        raise InputError('Collez le code SVG renvoyé par ChatGPT.')
    if len(value.encode('utf-8')) > MAX_SVG_BYTES:
        raise InputError('SVG trop volumineux : 300 Ko maximum.')
    stripped = value.strip()
    # Accept one exact Markdown fence, never extract a guessed SVG out of a conversation.
    fenced = re.fullmatch(r'```(?:svg|xml)?\s*\n([\s\S]*?)\n```', stripped)
    return fenced.group(1) if fenced else value


def check_svg(value, spec, workshop=None, *, source_mm_per_pixel=None):
    from .workshop_profile import new_order, validate
    if workshop is not None:
        workshop = new_order(validate(workshop))
    settings = validate_spec(spec)
    value = svg_text(value)
    try:
        root = ET.fromstring(value)
        for field, expected in [('width', spec['width_mm']), ('height', spec['height_mm'])]:
            dimension = root.get(field, '')
            if not dimension.endswith('mm') or float(dimension[:-2]) != expected:
                raise InputError('Le SVG doit déclarer width et height en mm, aux dimensions du brief.')
        viewport = [float(v) for v in re.split(r'[\s,]+', root.get('viewBox', '').strip())]
        if viewport != [0, 0, spec['width_mm'], spec['height_mm']]:
            raise InputError('Le viewBox doit être 0 0 largeur hauteur : une unité = un mm.')
        with TemporaryDirectory(prefix='acier-svg-check-') as temporary:
            source = Path(temporary) / 'motif.svg'
            source.write_text(value, encoding='utf-8')
            geometry = read_svg(source, settings.width_mm, settings.panel_height_mm, settings.tolerance_mm)
            rules = analysis_rules(settings, workshop=workshop, brief=spec)
            if source_mm_per_pixel is not None:
                rules["source_mm_per_pixel"] = source_mm_per_pixel
            result = analyze(geometry, settings, rules)
            result['findings'].extend(check_border(geometry, settings, spec['border_mm']))
            result['findings'].extend(check_protected_zones(geometry, spec))
            result['geometry_status'] = ('rejected' if any(f['severity']=='error' for f in result['findings'])
                                         else 'review_required' if result['findings'] else 'checked_in_supported_scope')
            verdict.attach(result, (settings.panel_width_mm, settings.panel_height_mm))
            normalized = Path(temporary) / 'preview.svg'
            write_svg(normalized, geometry, settings.width_mm, settings.panel_height_mm)
            result.update(preview_svg=normalized.read_text(), source_sha256=file_digest(source),
                          settings=asdict(settings), spec=dict(spec))
            return result
    except InputError:
        raise
    except (ValueError, TypeError, ZeroDivisionError, ET.ParseError, DefusedXmlException) as error:
        raise InputError(f'SVG illisible ou non pris en charge : {error}') from error


def _attach_workshop(sidecars, project, brief, spec, workshop):
    from .mechanical_case import Material, grade_yield, STEEL_GRADES
    if workshop is not None:
        from .workshop_profile import FILENAME, validate
        from .workshop_profile import new_order, brief_signature
        sidecars[FILENAME] = new_order(validate(workshop))
        brief['workshop_sha256'] = brief_signature(sidecars[FILENAME])
    # The grade named in the brief is the one to calculate with, not the default of a new project.
    grade = spec['material'].strip()
    if grade in STEEL_GRADES or any(row['grade'] == grade for row in (workshop or {}).get('stock', [])):
        properties = grade_yield(grade, spec['thickness_mm']) if grade in STEEL_GRADES else None
        project['mechanical']['material'] = Material(name=grade, **(properties or {"grade": grade})).to_dict()


def create_mask_project(folder, source, mask):
    """Import the raster trace and add the nominal metal specified in the image brief."""
    from .raster import image_metadata

    if not isinstance(mask, dict):
        raise InputError("Brief du masque PNG illisible.")
    spec = mask.get("spec")
    settings = validate_spec(spec)
    prompt, description = mask.get("prompt"), mask.get("description")
    target, tolerance = mask.get("target"), mask.get("tolerance")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 16000:
        raise InputError("Prompt du masque PNG illisible.")
    if not isinstance(description, str) or not description.strip() or len(description) > 2000:
        raise InputError("Description du masque PNG illisible.")
    if (type(target) not in (float, int) or not 0 < target < 100 or
            type(tolerance) not in (float, int) or not 0 < tolerance <= 25):
        raise InputError("Cible ou tolérance d’occultation invalide.")
    source = Path(source)
    if source.suffix.lower() != ".png":
        raise InputError("Choisissez le masque PNG.")
    with source.open("rb") as stream:
        if stream.read(8) != b"\x89PNG\r\n\x1a\n":
            raise InputError("Le fichier choisi doit être un PNG.")
    pixels = image_metadata(source)
    w, h = pixels["width"], pixels["height"]
    aspect = spec["width_mm"] / spec["height_mm"]
    if abs(w - h * aspect) > max(1, aspect):
        raise InputError(f"Le PNG mesure {w} × {h} pixels. Recadrez-le au cadre noir aux proportions "
                         f"{spec['width_mm']} × {spec['height_mm']} mm pour conserver le dessin entier.")
    workshop = mask.get("workshop")
    if workshop is not None:
        from .workshop_profile import validate
        workshop = validate(workshop)
    arbitration = mask.get("arbitration")
    if arbitration is not None:
        arbitration = validate_arbitration(arbitration)
    from .conformance import binarize, conform_trace, fit, repair_summary, vectorize_mask, without_specks
    repair = mask.get("local_attachments", False)
    if type(repair) is not bool:
        raise InputError("Option de raccords locaux invalide.")
    from .raster import normalized_image
    with TemporaryDirectory(prefix="acier-masque-") as scratch:
        work = Path(scratch)
        # Pin the same bytes for tracing, the archived original and the creation receipt.
        import shutil
        archive = work / "original" / source.name
        archive.parent.mkdir()
        shutil.copyfile(source, archive)
        if image_metadata(archive) != pixels:
            raise InputError("Le PNG a changé pendant la lecture. Rouvrez le fichier.")
        raster = archive
        if pixels["orientation"] != 1:
            raster = work / "oriented.png"
            with normalized_image(archive) as picture:
                picture.save(raster)
        mw, mh, threshold, _ = binarize(raster, work / "mask.png")
        geometry, _, _, tracing = vectorize_mask(work / "mask.png", work)
        placed, placement = fit(geometry, mw, mh, spec)
        vector = work / "masque.svg"
        write_svg(vector, placed, settings.panel_width_mm, settings.panel_height_mm)
        vector_versions = [vector]
        nominal = required_metal(spec)
        added_area = nominal.difference(placed).area
        if added_area > 1e-6:
            placed = placed.union(nominal)
            framed = work / "masque-gabarit.svg"
            write_svg(framed, placed, settings.panel_width_mm, settings.panel_height_mm)
            read_svg(framed, settings.panel_width_mm, settings.panel_height_mm, settings.tolerance_mm)
            vector_versions.append(framed)
        else:
            added_area = 0.0
        placed, specks = without_specks(placed, max(placement["scale_mm_per_px"]), nominal)
        if specks:
            cleaned = work / "masque-sans-poussieres.svg"
            write_svg(cleaned, placed, settings.panel_width_mm, settings.panel_height_mm)
            vector_versions.append(cleaned)
        if repair:
            _, repair_svg, _, repair_report = conform_trace(
                placed, spec, max(placement["scale_mm_per_px"]), workshop, preserve_details=True)
            repair = not repair_report.get("photo_review_required", False)
            repaired_summary = repair_summary(repair_report)
            if repair:
                repaired = work / "masque-raccorde.svg"
                repaired.write_text(repair_svg, encoding="utf8")
                vector_versions.append(repaired)
        projects.new_project(folder, archive, asdict(settings), source_provenance={
            "kind": "generated_manual", "reference": "Masque PNG importé avec le brief image", "provider_connected": False})
        root, project = projects.load(folder)
        original = project["source"]
        versions = [original]
        for item in vector_versions:
            relative = "sources/" + item.name
            destination = root / relative
            shutil.copyfile(item, destination)
            versions.append({"path": relative, "original_name": original["original_name"],
                             "sha256": file_digest(destination)})
    vector_source = versions[-1]
    project.update(source_versions=versions, source_cursor=len(versions)-1, source=vector_source)
    brief = {"schema_version": 1, "kind": "CuttingBrief", "spec": spec, "prompt": prompt, "description": description,
             "source_sha256": vector_source["sha256"],
             **({"arbitration": arbitration} if arbitration is not None else {}),
             "image_mask": {
                 "target_percent": target, "tolerance_points": tolerance, "black_is_metal": True,
                 "original_sha256": original["sha256"], "pixels": [w, h], "traced_pixels": [mw, mh],
                 "required_metal": {"border_mm": spec["border_mm"], "added_area_mm2": added_area,
                                    "protected_zone_count": len(spec.get("protected_zones", []))},
                 "local_attachments": repair, "local_attachments_requested": mask.get("local_attachments", False),
                 # Floating trace debris taken out at import, one undo step of its own.
                 **({"specks_removed": specks} if specks else {}),
                 # What the requested repair changed, kept with the brief so the drift stays auditable.
                 **({"repair": repaired_summary} if mask.get("local_attachments", False) else {}),
                 "threshold": threshold, "vectorization": tracing, "placement": placement}}
    sidecars = {"cutting-brief.json": brief}
    _attach_workshop(sidecars, project, brief, spec, workshop)
    projects.save(root, project, sidecars=sidecars)
    return projects.snapshot(root)


def create_svg_draft(value, spec, prompt, *, root=None, repair_disconnected=False, description='', workshop=None, generation=None, arbitration=None):
    # Recheck at publication; a previous frontend result is never trusted.
    if arbitration is not None:
        arbitration = validate_arbitration(arbitration)
    checked = check_svg(value, spec, workshop)
    if type(repair_disconnected) is not bool:
        raise InputError('repair_disconnected : booléen requis.')
    errors = [f['code'] for f in checked['findings'] if f['severity'] == 'error']
    repairable = bool(errors) and all(code == 'DISCONNECTED_METAL' for code in errors)
    if checked['geometry_status'] == 'rejected' and not (repair_disconnected and repairable):
        if "PROTECTED_ZONE_CUT" in errors:
            raise InputError("Une zone de métal réservée est entamée. Corrigez le dessin avant de créer le projet.")
        raise InputError('Métal vide ou détaché : corrigez le SVG avant de créer le projet.')
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 100_000:
        raise InputError('Prompt de conception requis, au plus 100 000 caractères.')
    if not isinstance(description,str) or len(description)>2000:
        raise InputError('Description du motif : 2 000 caractères maximum.')
    origin = {"kind":"generated_manual", "reference":"ChatGPT copier-coller", "provider_connected":False}
    if generation is not None:
        from .local_generation import validate_archive
        validate_archive(generation, value)
        row = generation["candidates"][generation["selected"]]
        origin = {"kind":"generated_local", "reference":(row["model"] + (" · dessin retouché" if generation.get("edited") else ""))[:160], "provider_connected":True}
    root = Path(root) if root is not None else drafts.library_root()
    staging = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        from .project_creation import prepared_target
        managed = prepared_target('create_generated_svg_draft')
        staging = managed or Path(mkdtemp(prefix='.creating-chatgpt-', dir=root))
        with TemporaryDirectory(prefix='acier-svg-source-') as temporary:
            source = Path(temporary) / ("motif-ia-locale.svg" if generation else "motif-chatgpt.svg")
            source.write_text(svg_text(value), encoding='utf-8')
            projects.new_project(staging, source, checked['settings'],
                                 source_provenance=origin)
        brief = {'schema_version': 1, 'kind': 'CuttingBrief',
                   'prompt': prompt, 'description':description,'spec': spec, 'source_sha256': checked['source_sha256'],
                   'opened_for_bridge_repair': repair_disconnected and repairable,
                   **({'generation': generation} if generation else {}),
                   **({'arbitration': arbitration} if arbitration is not None else {}),
                   'preflight': {key: checked[key] for key in ('geometry_status', 'manufacturing_status', 'findings')}}
        _, project = projects.load(staging)
        sidecars = {'cutting-brief.json': brief}
        _attach_workshop(sidecars, project, brief, spec, workshop)
        projects.save(staging, project, sidecars=sidecars)
        projects.analyze_project(staging)
        if managed is not None:
            return projects.snapshot(staging)
        destination = root/staging.name.removeprefix('.creating-')
        if destination.exists():
            raise InputError('Destination déjà présente ; aucune donnée remplacée.')
        staging.rename(destination)
        staging = destination
        return projects.snapshot(destination)
    except (OSError, InputError) as error:
        location = f' Données conservées : {staging}.' if staging is not None else ''
        raise InputError(f'Création du projet interrompue : {error}.{location}', code='draft_creation') from error


def resume_workflow(root):
    with projects.project_writer(root):
        root,project=projects.load(root)
        revision,folder,report=projects.active(root,project)
        brief=load_project_brief(root)
        if brief is None:
            raise InputError('Ce projet ne contient pas de brief ChatGPT enregistré. Vous pouvez décrire un nouveau motif avec ses réglages.')
        if report.get('cutting_brief',{}).get('sha256')!=file_digest(root/'cutting-brief.json'):
            raise InputError('Le brief a changé depuis l’analyse ; réanalysez le projet avant de le reprendre.')
        if project['settings']['panels']!=1:
            raise InputError('La reprise ChatGPT porte sur un seul panneau. Utilisez le SVG exporté du panneau choisi.')
        settings=project['settings']
        spec={**brief['spec'],**{value:settings[key] for key,value in
            [('panel_width_mm','width_mm'),('panel_height_mm','height_mm'),('thickness_mm','thickness_mm'),
             ('ligament_alert_mm','bridge_mm'),('hole_alert_mm','hole_mm'),('tolerance_mm','tolerance_mm')]}}
        drawing = (folder/"panel-01.svg").read_text()
        if brief.get("generation") and project["source"]["sha256"] == brief["source_sha256"]:
            from shapely import wkt
            original = projects.local_file(root, project["source"]["path"])
            if original.suffix == ".svg" and file_digest(original) == brief["source_sha256"]:
                if (spec["width_mm"],spec["height_mm"]) == (brief["spec"]["width_mm"],brief["spec"]["height_mm"]):
                    metal = read_svg(original,spec["width_mm"],spec["height_mm"],spec["tolerance_mm"])
                    if metal.equals(wkt.loads((folder/"panel-01.wkt").read_text())):
                        drawing = original.read_text()
        return {**({'generation': brief['generation']} if 'generation' in brief else {}),
                **({'arbitration': brief['arbitration']} if 'arbitration' in brief else {}),
                'svg':drawing,'spec':spec,'description':brief.get('description',''),
                'saved_prompt':brief['prompt'],'revision':revision['id'],
                'settings_changed':spec!=brief['spec'],'source_changed':project['source']['sha256']!=brief['source_sha256']}
