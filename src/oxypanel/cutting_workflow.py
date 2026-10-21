"""Local preflight for generated SVGs, using the same parser and geometry checks as projects."""
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
import math
import re

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException
from shapely.geometry import box

from . import drafts, projects, verdict
from .geometry import analysis_rules, analyze, finding
from .mechanical_case import file_digest, read_json, write_json
from .model import InputError, Settings
from .svg import read_svg, write_svg

MAX_SVG_BYTES = 300_000
SPEC_KEYS = {'width_mm', 'height_mm', 'thickness_mm', 'bridge_mm', 'hole_mm',
             'border_mm', 'tolerance_mm', 'process', 'material', 'supplier'}


def check_border(geometry, settings, border):
    frame = box(0, 0, settings.panel_width_mm, settings.panel_height_mm)
    if 2*border < min(settings.panel_width_mm, settings.panel_height_mm):
        frame = frame.difference(box(border, border, settings.panel_width_mm-border, settings.panel_height_mm-border))
    missing = frame.difference(geometry).area
    if missing <= 1e-6:
        return []
    return [finding('BORDER_INTERRUPTED', 'warning',
                    f'La bordure continue de {border:g} mm demandée dans le brief n’est pas conservée partout.',
                    required_border_mm=border, missing_metal_mm2=missing)]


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
    return brief


def brief_findings(geometry, settings, brief):
    spec=brief['spec']
    changed=any(getattr(settings,key)!=spec[value] for key,value in
                [('panel_width_mm','width_mm'),('panel_height_mm','height_mm'),
                 ('thickness_mm','thickness_mm'),('ligament_alert_mm','bridge_mm'),
                 ('hole_alert_mm','hole_mm'),('tolerance_mm','tolerance_mm')]) or settings.panels!=1
    findings=check_border(geometry,settings,spec['border_mm'])
    if changed:
        findings.append(finding('BRIEF_SETTINGS_CHANGED','warning',
            'Les réglages diffèrent du brief ChatGPT enregistré. Actualisez le brief et faites revoir ces valeurs par l’atelier.'))
    return findings


def project_rules(root, settings):
    """Thresholds from the workshop profile measurements, else the brief, else settings,
    with the project material and site that the stiffness indicators use and cite."""
    from . import workshop_profile
    brief=load_project_brief(root)
    return analysis_rules(settings, workshop=workshop_profile.load(root)['profile'],
                          brief=brief['spec'] if brief else None, material=projects.project_material(root),
                          site=projects.project_site(root))


def analyze_project_geometry(root, geometry, settings):
    """Use the same brief requirements in transient previews and applied revisions."""
    result=analyze(geometry,settings,project_rules(root,settings))
    brief=load_project_brief(root)
    if brief:
        result['findings'].extend(brief_findings(geometry,settings,brief))
        if result['geometry_status']!='rejected' and result['findings']:
            result['geometry_status']='review_required'
        verdict.attach(result, (settings.panel_width_mm, settings.panel_height_mm))
    return result


def apply_project_brief(root, folder, project):
    """Keep the extra border requirement visible after import, reanalysis and correction."""
    brief=load_project_brief(root)
    if brief is None:return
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
        panel['findings'].extend(brief_findings(geometry, settings, brief))
        if panel['geometry_status'] != 'rejected' and panel['findings']:
            panel['geometry_status'] = 'review_required'
        verdict.attach(panel, (settings.panel_width_mm, settings.panel_height_mm))
    report['verdict'] = verdict.combine([panel['verdict'] for panel in report['panels']])
    write_json(folder/'report.json', report)
    write_html(folder/'report.html', report, [(folder/f'panel-{p["index"]:02d}.svg').read_text() for p in report['panels']])


def validate_spec(spec):
    if not isinstance(spec, dict) or set(spec) != SPEC_KEYS:
        raise InputError('Paramètres de découpe incomplets ou inconnus.')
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


def check_svg(value, spec):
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
            result = analyze(geometry, settings, analysis_rules(settings, brief=spec))
            result['findings'].extend(check_border(geometry, settings, spec['border_mm']))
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


def create_svg_draft(value, spec, prompt, *, root=None, repair_disconnected=False, description=''):
    # Recheck at publication; a previous frontend result is never trusted.
    checked = check_svg(value, spec)
    if type(repair_disconnected) is not bool:
        raise InputError('repair_disconnected : booléen requis.')
    errors = [f['code'] for f in checked['findings'] if f['severity'] == 'error']
    repairable = bool(errors) and all(code == 'DISCONNECTED_METAL' for code in errors)
    if checked['geometry_status'] == 'rejected' and not (repair_disconnected and repairable):
        raise InputError('Métal vide ou détaché : corrigez le SVG avant de créer le projet.')
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 100_000:
        raise InputError('Prompt de conception requis, au plus 100 000 caractères.')
    if not isinstance(description,str) or len(description)>2000:
        raise InputError('Description du motif : 2 000 caractères maximum.')
    root = Path(root) if root is not None else drafts.library_root()
    staging = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        from .project_creation import prepared_target
        managed = prepared_target('create_generated_svg_draft')
        staging = managed or Path(mkdtemp(prefix='.creating-chatgpt-', dir=root))
        with TemporaryDirectory(prefix='acier-svg-source-') as temporary:
            source = Path(temporary) / 'motif-chatgpt.svg'
            source.write_text(svg_text(value), encoding='utf-8')
            projects.new_project(staging, source, checked['settings'],
                                 source_provenance={'kind':'generated_manual','reference':'ChatGPT copier-coller',
                                                    'provider_connected':False})
        brief = {'schema_version': 1, 'kind': 'CuttingBrief',
                   'prompt': prompt, 'description':description,'spec': spec, 'source_sha256': checked['source_sha256'],
                   'opened_for_bridge_repair': repair_disconnected and repairable,
                   'preflight': {key: checked[key] for key in ('geometry_status', 'manufacturing_status', 'findings')}}
        _, project = projects.load(staging)
        projects.save(staging, project, sidecars={'cutting-brief.json': brief})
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
        return {'svg':(folder/'panel-01.svg').read_text(),'spec':spec,'description':brief.get('description',''),
                'saved_prompt':brief['prompt'],'revision':revision['id'],
                'settings_changed':spec!=brief['spec'],'source_changed':project['source']['sha256']!=brief['source_sha256']}
