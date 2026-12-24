"""Checked import candidates, published with one project-pointer replacement."""
from copy import deepcopy
from pathlib import Path
import re
import json
import shutil
import tempfile
import uuid

from . import projects
from .import_framing import active as active_framing
from .import_preview import _identity
from .mechanical_case import digest, file_digest, read_json, write_json
from .model import Settings, InputError

STATE_KEYS = ('settings', 'mechanical', 'raster', 'source', 'active_revision', 'dirty')


def state(project):
    return {**{k: deepcopy(project[k]) for k in STATE_KEYS},
            'source_cursor': project.get('source_cursor', len(project.get('source_versions', [project['source']])) - 1),
            'import_framing': project.get('import_framing')}


def _id(identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r'import-[a-f0-9]{24}', identifier):
        raise InputError('Candidat d’import inconnu.', code='schema')
    return identifier


def _read(root, identifier, sha):
    from .review_journal import _safe
    folder = _safe(root, 'import-candidates/' + _id(identifier))
    metadata = read_json(_safe(root,str((folder/'candidate.json').relative_to(root))))
    if (not isinstance(metadata, dict) or metadata.get('sha256') != sha
            or digest({k: v for k, v in metadata.items() if k != 'sha256'}) != sha):
        raise InputError('Candidat d’import modifié.', code='import_candidate_changed')
    for path, expected in metadata['files'].items():
        if file_digest(_safe(folder, path)) != expected:
            raise InputError('Pièce du candidat modifiée.', code='import_candidate_changed')
    return folder, metadata


def recheck(folder, candidate, root):
    """Recompute each panel's findings and verify both interchange formats."""
    from shapely import wkt
    from .cli import panel_rules
    from .cutting_workflow import project_rules
    from .geometry import analyze
    from .svg import read_svg
    from .dxf import compare
    from .dxf_check import proof
    settings = Settings(**candidate['settings'])
    rules = project_rules(root, settings)
    report = read_json(folder / "report.json")
    raster = report.get("raster")
    if raster and any("source_mm_per_pixel" in panel["rules"] for panel in candidate["after_panels"]):
        rules["source_mm_per_pixel"] = raster.get("photo_mm_per_pixel", raster["mm_per_pixel"])
    if raster and "reading_doubt" in raster:
        rules["image_reading"] = raster["reading_doubt"]
    for panel in candidate['after_panels']:
        base = folder / f'panel-{panel["index"]:02d}'
        geometry = wkt.loads(base.with_suffix('.wkt').read_text())
        analysis = analyze(geometry, settings, panel_rules(rules, report, panel["index"]))
        # A candidate prepared before the per-criterion verdict has none to compare.
        if any(analysis[key] != panel.get(key) for key in analysis if key in panel or key != 'verdict'):
            raise InputError('Les contrôles du candidat ont changé.', code='import_candidate_changed')
        reread = read_svg(base.with_suffix('.svg'), settings.panel_width_mm, settings.panel_height_mm, settings.tolerance_mm)
        if not compare(geometry, reread, settings.tolerance_mm)['passed']:
            raise InputError('Contours du candidat différents.', code='import_candidate_changed')
        if panel['geometry_status'] != 'rejected':
            reread = proof(base.with_suffix('.dxf'), geometry, settings, f'Panneau {panel["index"]}',
                           panel.get('dxf_roundtrip'))
            if not reread['passed']:
                raise InputError('DXF du candidat différent.', code='import_candidate_changed')


def _panels(folder, report):
    return [{**p, 'preview_svg': (folder / f'panel-{p["index"]:02d}.svg').read_text(),
             'report_path': str(folder / 'report.html')} for p in report['panels']]


def prepare(root, updated, source_sha, revision, settings, mechanical, raster, normalize_svg=False, svg_strokes='refuse'):
    if type(normalize_svg) is not bool:
        raise InputError('Choix de normalisation invalide.', code='schema')
    # Thick strokes are converted or ignored only while normalizing: the new source then holds surfaces.
    if svg_strokes != 'refuse' and not normalize_svg:
        raise InputError('Convertir ou ignorer les traits demande de normaliser le SVG.', code='schema')
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        _identity(project, updated, source_sha, revision)
        target_settings = projects.validated_configuration(settings, mechanical, raster)
        identifier = 'import-' + uuid.uuid4().hex[:24]
        before_panels = []
        before_settings = None
        if revision is not None:
            entry = next(r for r in project['revisions'] if r['id'] == revision)
            previous = projects.local_file(root, entry['directory'])
            if file_digest(previous / 'report.json') != entry['report_sha256']:
                raise InputError('Révision précédente modifiée.', code='import_candidate_changed')
            old_report = read_json(previous / 'report.json')
            for path, sha in old_report['artifacts'].items():
                if file_digest(projects.local_file(previous, path)) != sha:
                    raise InputError('Révision précédente modifiée.', code='import_candidate_changed')
            before_panels = _panels(previous, old_report)
            before_settings = old_report['settings']
        with tempfile.TemporaryDirectory(prefix='.import-stage-', dir=root) as temporary:
            temporary = Path(temporary)
            source = projects.local_file(root, project['source']['path'])
            selected_source = deepcopy(project['source'])
            normalization = None
            if normalize_svg:
                if source.suffix.lower() != '.svg':
                    raise InputError('La normalisation concerne un SVG.', code='schema')
                from .svg_normalization import normalize
                normalized = temporary / (identifier + '.svg')
                normalization = normalize(source, normalized, Settings(**target_settings), svg_strokes)
                selected_source = {'path': 'sources/' + normalized.name, 'sha256': file_digest(normalized),
                                   'original_name': project['source']['original_name'], 'normalization': identifier}
                source = normalized
            folder = temporary / 'revision'
            from .source_import import import_origin
            origin = project.get('import_origin')
            if origin is None:
                original = project.get('source_versions', [project['source']])[0]
                origin = import_origin(root, projects.local_file(root, original['path']),
                                       {'kind': 'unknown', 'reference': 'Ancien projet sans provenance déclarée'})
            from .cli import process
            report = process(source, folder, Settings(**target_settings), threshold=raster['threshold'],
                             invert=raster['invert'], raster_options=raster, import_origin=origin,
                             source_root=root, input_version=selected_source,
                             import_framing=None if normalize_svg else active_framing(project))
            if normalize_svg:
                contract = report['source_import']
                contract['input']['path'] = selected_source['path']
                contract['sha256'] = digest({k: v for k, v in contract.items() if k != 'sha256'})
                write_json(folder / 'source-import.json', contract)
                report['artifacts']['source-import.json'] = file_digest(folder / 'source-import.json')
            target_project = {**project, 'settings': target_settings, 'mechanical': mechanical, 'raster': raster}
            from .cutting_workflow import apply_project_brief
            write_json(folder / 'report.json', report)
            apply_project_brief(root, folder, target_project)
            report = read_json(folder / 'report.json')
            from .report import write_html
            write_html(folder / 'report.html', report, [p['preview_svg'] for p in _panels(folder, report)])
            entry = {'id': 'revision-' + uuid.uuid4().hex[:12], 'directory': 'revisions/' + identifier,
                     'created_utc': projects.stamp(), 'settings': target_settings, 'raster': raster,
                     'source_sha256': selected_source['sha256'], 'report_sha256': file_digest(folder / 'report.json')}
            after = {**state(project), 'settings': target_settings, 'mechanical': mechanical, 'raster': raster,
                     'source': selected_source, 'active_revision': entry['id'], 'dirty': False}
            if normalize_svg:
                after['source_cursor'] += 1
            body = {'schema_version': 1, 'kind': 'ImportCandidate', 'id': identifier, 'path': str(root),
                    'expected_updated_utc': updated, 'expected_source_sha256': source_sha, 'expected_revision': revision,
                    'requested_settings': settings, 'requested_mechanical': mechanical, 'requested_raster': raster,
                    'settings': target_settings, 'raster': raster, 'mechanical': mechanical, 'normalization': normalization,
                    'before_settings': before_settings, 'before_panels': before_panels, 'after_panels': _panels(folder, report),
                    'before': state(project), 'after': after, 'revision': entry,
                    'files': {str(p.relative_to(temporary)): file_digest(p) for p in temporary.rglob('*') if p.is_file()},
                    'before_sha256': digest(state(project)), 'after_sha256': digest(after),
                    'purpose': 'checked_import_candidate_not_applied', 'persisted': True, 'applied': False}
            body['sha256'] = digest(body)
            # Paths returned to the UI identify preserved files, not the staging directory.
            # Update them before the final checksum and directory publication.
            for p in body['after_panels']:
                p['report_path'] = str(root / 'import-candidates' / identifier / 'revision/report.html')
            body['sha256'] = digest({k: v for k, v in body.items() if k != 'sha256'})
            if (any(len(p['preview_svg']) > 1024 * 1024 for p in before_panels + body['after_panels'])
                    or len(json.dumps(body, ensure_ascii=False).encode()) > 8 * 1024 * 1024):
                raise InputError('Comparaison trop volumineuse.', code='import_candidate_limit')
            write_json(temporary / 'candidate.json', body)
            _identity(projects.load(root)[1], updated, source_sha, revision)
            destination = root / 'import-candidates' / identifier
            destination.parent.mkdir(exist_ok=True)
            temporary.rename(destination)
        return body


def _restore(project, restored):
    for key in STATE_KEYS:
        project[key] = deepcopy(restored[key])
    project['source_cursor'] = restored['source_cursor']
    if restored['import_framing'] is None:
        project.pop('import_framing', None)
    else:
        project['import_framing'] = deepcopy(restored['import_framing'])


def apply(root, identifier, sha, updated, source_sha, revision):
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        _identity(project, updated, source_sha, revision)
        folder, candidate = _read(root, identifier, sha)
        if (candidate['expected_updated_utc'] != updated or candidate['expected_source_sha256'] != source_sha
                or candidate['expected_revision'] != revision or digest(state(project)) != candidate['before_sha256']):
            raise InputError('Le candidat appartient à une autre version du projet.', code='import_candidate_conflict')
        recheck(folder / 'revision', candidate, root)
        from .review_journal import _safe
        target = _safe(root, candidate['revision']['directory'])
        if target.exists():
            raise InputError('Publication déjà préparée : vérifiez le projet.', code='import_candidate_conflict')
        # Publish immutable files first. Failure never selects an incomplete revision.
        target.parent.mkdir(exist_ok=True)
        shutil.copytree(folder / 'revision', target)
        if candidate['normalization']:
            source = _safe(root, candidate['after']['source']['path'])
            if source.exists():
                raise InputError('Source normalisée déjà présente.', code='import_candidate_conflict')
            shutil.copyfile(folder / (identifier + '.svg'), source)
            versions = project.setdefault('source_versions', [project['source']])
            cursor = project.get('source_cursor', len(versions) - 1)
            project['source_versions'] = versions[:cursor + 1] + [deepcopy(candidate['after']['source'])]
        else:
            project.setdefault('source_versions', [project['source']])
        project['revisions'].append(deepcopy(candidate['revision']))
        _restore(project, candidate['after'])
        project['last_import_candidate'] = {'id': identifier, 'sha256': sha}
        # Validate all files and the complete snapshot before the single project save.
        projects._validate_project(root, project)
        projects.active(root, project)
        from .source_import import validate_contract
        validate_contract(root, target, read_json(target / 'report.json')['source_import'])
        projects.save(root, project)
        return projects.snapshot(root)


def history_state(root, project):
    last = project.get('last_import_candidate')
    if not last:
        return {'can_undo': False, 'can_redo': False}
    _, candidate = _read(root, last['id'], last['sha256'])
    current = digest(state(project))
    return {'can_undo': current == candidate['after_sha256'], 'can_redo': current == candidate['before_sha256']}


def restore_history(root, project, direction, check=None):
    available = history_state(root, project)
    if not available['can_undo' if direction == -1 else 'can_redo']:
        return None
    last = project['last_import_candidate']
    _, candidate = _read(root, last['id'], last['sha256'])
    _restore(project, candidate['before' if direction == -1 else 'after'])
    projects._validate_project(root, project)
    if not project['dirty'] and project['active_revision']:
        projects.active(root, project)
    if check is not None:
        # Protected zones: the caller refuses here, before the restored state is written.
        check(project)
    projects.save(root, project)
    return projects.snapshot(root)
