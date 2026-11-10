"""Versioned motif library shared with the desktop, distributed as package data."""
from contextlib import contextmanager
from hashlib import sha256
from importlib.resources import as_file, files
import json
import math
from pathlib import Path
import re

from .model import InputError

RESOURCE_ROOT = files('oxypanel').joinpath('data', 'motifs')
CATALOG_PATH = RESOURCE_ROOT.joinpath('catalog.json')
SOURCES = RESOURCE_ROOT.joinpath('sources')
IDENTIFIER = re.compile(r'^[a-z][a-z0-9-]*$')
FILENAME = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9._-]*\.(svg|dxf|png|jpg|jpeg)$')
HASH = re.compile(r'^[0-9a-f]{64}$')
PARAMETRIC_FAMILIES = ('treillis', 'nid-abeille', 'moucharabieh')
STATUSES = {'not_checked', 'checked_in_supported_scope', 'review_required', 'rejected'}


def _fail(message):
    raise InputError('Catalogue de motifs : ' + message, code='schema')


def _text(value, key):
    if not isinstance(value, str) or not value.strip():
        _fail(f'{key} : texte requis')
    return value


def validate_catalog(value):
    """Validate metadata without reading files; used for imported test catalogues too."""
    if not isinstance(value, dict) or value.get('kind') != 'AcierCortenMotifCatalog':
        _fail('objet de catalogue requis')
    if type(value.get('schemaVersion')) is not int or value['schemaVersion'] != 1:
        _fail('version de schéma non prise en charge')
    entries = value.get('entries')
    if not isinstance(entries, list) or not entries:
        _fail('liste de motifs vide ou absente')
    seen, aliases = set(), set()
    for row in entries:
        if not isinstance(row, dict):
            _fail('entrée objet requise')
        identifier = _text(row.get('id'), 'id')
        if not IDENTIFIER.fullmatch(identifier) or identifier in seen:
            _fail('identifiant invalide ou dupliqué')
        seen.add(identifier)
        if type(row.get('version')) is not int or row['version'] < 1:
            _fail('version du motif invalide')
        for key in ('title', 'summary'):
            _text(row.get(key), key)
        if row.get('category') not in ('decorative', 'technical'):
            _fail('catégorie invalide')
        if row.get('collection', 'examples') not in ('atelier', 'examples', 'parametric'):
            _fail('collection invalide')
        parametric = row.get('parametric')
        if ('parametric' in row or row.get('collection') == 'parametric') and not (
                row.get('collection') == 'parametric' and isinstance(parametric, dict) and set(parametric) == {'family'}
                and parametric['family'] in PARAMETRIC_FAMILIES):
            _fail('famille paramétrique invalide')
        if row.get('family') not in ('botanical', 'geometric', 'linear', 'triptych', 'reference'):
            _fail('famille invalide')
        if row.get('polarity') != 'filled_is_metal':
            _fail('polarité métal/vide non prise en charge')
        if row.get('expectedGeometry') not in STATUSES:
            _fail('statut géométrique invalide')
        if type(row.get('panels')) is not int or row['panels'] not in (1, 2, 3):
            _fail('nombre de panneaux invalide')
        for key in ('panelWidthMm', 'panelHeightMm'):
            number = row.get(key)
            if type(number) not in (int, float) or not math.isfinite(number) or number <= 0:
                _fail(f'{key} : dimension finie positive requise')
        for key in ('source', 'thumbnail'):
            name = _text(row.get(key), key)
            if not FILENAME.fullmatch(name) or '..' in name:
                _fail(f'{key} : nom de ressource refusé')
        if row['thumbnail'].lower().endswith('.dxf'):
            _fail('miniature SVG ou image requise')
        for key in ('sourceSha256', 'thumbnailSha256'):
            if not HASH.fullmatch(_text(row.get(key), key)):
                _fail(f'{key} : empreinte SHA-256 requise')
        mounting = row.get('mounting')
        if 'mounting' in row and not (
                isinstance(mounting, dict) and set(mounting) == {'supports', 'embedmentMm'}
                and mounting['supports'] == 'ground_stakes' and type(mounting['embedmentMm']) in (int, float)
                and 50 <= mounting['embedmentMm'] <= 1000):
            _fail('pose invalide')
        provenance = row.get('provenance')
        if not isinstance(provenance, dict):
            _fail('provenance requise')
        _text(provenance.get('kind'), 'provenance.kind')
        _text(provenance.get('reference'), 'provenance.reference')
        reference = row.get('reference')
        if reference is not None:
            _validate_reference(row, reference)
        legacy = row.get('legacy')
        if legacy is None and 'legacy' not in row:
            continue
        if not isinstance(legacy, dict) or legacy.get('kind') not in ('preset', 'trial'):
            _fail('alias historique invalide')
        alias = (legacy['kind'], _text(legacy.get('id'), 'legacy.id'))
        if not IDENTIFIER.fullmatch(alias[1]) or alias in aliases:
            _fail('alias historique invalide ou dupliqué')
        aliases.add(alias)
        if alias[0] == 'trial':
            _text(row.get('lookFor'), 'lookFor')
    return value


def _validate_reference(row, reference):
    if not isinstance(reference, dict):
        _fail('référence géométrique invalide')
    for key in ('sourceSha256', 'panelWidthMm', 'panelHeightMm', 'panels'):
        if reference.get(key) != row[key]:
            _fail('référence géométrique périmée : ' + key)
    for key in ('gapMm', 'thicknessMm', 'densityKgM3', 'metalAreaMm2', 'massKg', 'openAreaPercent'):
        number = reference.get(key)
        if type(number) not in (int, float) or not math.isfinite(number) or number < 0:
            _fail('référence géométrique non finie ou négative : ' + key)
    if reference['thicknessMm'] <= 0 or reference['densityKgM3'] <= 0 or reference['gapMm'] != 30:
        _fail('configuration de référence non prise en charge')
    gross = row['panelWidthMm'] * row['panelHeightMm'] * row['panels']
    area = reference['metalAreaMm2']
    if area <= 0 or area > gross or reference['openAreaPercent'] > 100:
        _fail('surface de référence incohérente')
    if not math.isclose(reference['massKg'], area * reference['thicknessMm'] * reference['densityKgM3'] * 1e-9, rel_tol=1e-8):
        _fail('masse de référence incohérente')
    if not math.isclose(reference['openAreaPercent'], 100*(1-area/gross), abs_tol=1e-8):
        _fail('ouverture de référence incohérente')
    if reference.get('geometryStatus') != row['expectedGeometry'] or type(reference.get('dxfRoundtrip')) is not bool:
        _fail('statut de référence incohérent')


def _resource(sources, name):
    resource = sources.joinpath(name)
    # File-system installations must not follow a symlink outside the library.
    if isinstance(resource, Path) and resource.resolve().parent != sources.resolve():
        _fail('ressource hors de la bibliothèque')
    if not resource.is_file():
        _fail('ressource introuvable : ' + name)
    return resource


def read_catalog(path=None, sources=None):
    path = CATALOG_PATH if path is None else Path(path)
    sources = SOURCES if sources is None else Path(sources)
    try:
        value = validate_catalog(json.loads(path.read_text(encoding='utf-8')))
        hashes = {}
        for row in value['entries']:
            for key, expected in [('source', 'sourceSha256'), ('thumbnail', 'thumbnailSha256')]:
                name = row[key]
                if name not in hashes:
                    hashes[name] = sha256(_resource(sources, name).read_bytes()).hexdigest()
                if hashes[name] != row[expected]:
                    _fail('empreinte différente : ' + name)
        return value
    except (OSError, ValueError) as exc:
        if isinstance(exc, InputError):
            raise
        _fail('lecture impossible : ' + str(exc))


def legacy_entries(kind):
    """Preserve legacy IDs without maintaining another authoritative JSON catalog."""
    return [{**row, 'id': row['legacy']['id'], 'catalogId': row['id']}
            for row in read_catalog()['entries'] if row.get('legacy', {}).get('kind') == kind]


def find_entry(identifier=None, *, kind=None, legacy_id=None):
    for row in read_catalog()['entries']:
        if identifier is not None and row['id'] == identifier:
            return row
        if kind is not None and row.get('legacy') == {'kind': kind, 'id': legacy_id}:
            return row
    raise InputError('Motif inconnu', code='schema')


@contextmanager
def source_file(entry):
    """Materialize package resources only while the new project copies its source."""
    resource = _resource(SOURCES, entry['source'])
    with as_file(resource) as path:
        if sha256(path.read_bytes()).hexdigest() != entry['sourceSha256']:
            _fail('source modifiée depuis la sélection')
        yield path


def motif_options(options=None):
    from .mechanical_case import number
    if options is None:
        return {'thickness_mm': 3, 'density_kg_m3': 7850}
    if not isinstance(options, dict) or set(options) != {'thickness_mm', 'density_kg_m3'}:
        raise InputError('Épaisseur et masse volumique requises pour le motif', code='schema')
    return {'thickness_mm': number(options['thickness_mm'], 'thickness_mm', 1e-6),
            'density_kg_m3': number(options['density_kg_m3'], 'density_kg_m3', 1e-12)}


def entry_site(row):
    """« Site et pose » of a catalogue entry: planted for a stake panel, otherwise None (the provisional defaults).

    A stake panel opens planted: judged between two posts, its wind check would mean nothing."""
    if 'mounting' not in row:
        return None
    from .site_conditions import default_site
    return {**default_site(), 'supports': 'ground_stakes', 'embedment_mm': row['mounting']['embedmentMm']}


def open_motif(folder, identifier, *, options=None, parameters=None):
    """New project from a catalogue entry. A parametric family is generated again at the chosen
    thickness: `parameters` (its settings, defaults when None) are refused outside the rules."""
    from .projects import new_project
    row = find_entry(identifier)
    properties = motif_options(options)
    from . import parametric_motifs
    family = parametric_motifs.family_of(row)
    if family is not None:
        return _open_parametric(folder, row, family, properties, parameters)
    if parameters is not None:
        raise InputError('Ce motif n’a pas de réglages paramétriques', code='schema')
    origin = {key: row[key] for key in ('id', 'version', 'sourceSha256', 'polarity', 'provenance')}
    site = entry_site(row)
    with source_file(row) as source:
        return new_project(folder, source, {
            'panel_width_mm': row['panelWidthMm'], 'panel_height_mm': row['panelHeightMm'],
            'panels': row['panels'], 'gap_mm': 30, **properties,
        }, catalog_origin=origin, site=site)


def _open_parametric(folder, row, family, properties, parameters):
    import tempfile
    from . import parametric_motifs
    from .projects import new_project
    thickness, density = properties['thickness_mm'], properties['density_kg_m3']
    if parameters is None:
        parameters = parametric_motifs.defaults(family, thickness, density_kg_m3=density)
    generated = parametric_motifs.generate(family, parameters, thickness, density_kg_m3=density)
    values = generated['parameters']
    with tempfile.TemporaryDirectory(prefix='acier-parametric-') as staging:
        source = Path(staging) / row['source']
        source.write_text(generated['svg'], encoding='utf-8')
        return new_project(folder, source, {
            'panel_width_mm': values['width_mm'], 'panel_height_mm': values['height_mm'],
            'panels': 1, 'gap_mm': 30, **properties,
        }, catalog_origin=parametric_motifs.origin(row, generated))
