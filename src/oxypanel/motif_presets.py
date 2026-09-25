"""Default example motifs shipped with the app. A chosen file is copied into a new project."""
import json
import math
from pathlib import Path

from .model import InputError
from .motif_catalog import CATALOG_PATH, SOURCES, find_entry, legacy_entries, open_motif

EXAMPLES = SOURCES
SUFFIXES = {'.svg', '.dxf', '.png', '.jpg', '.jpeg'}


def load_catalog(path=None):
    if path is None or Path(path) == CATALOG_PATH:
        return legacy_entries('preset')
    rows = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(rows, list) or not rows:
        raise InputError('Catalogue de motifs illisible')
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise InputError('Entrée de catalogue illisible')
        identifier = row.get('id')
        if not isinstance(identifier, str) or not identifier or identifier in seen:
            raise InputError('Identifiant de preset illisible')
        seen.add(identifier)
        source = row.get('source')
        if not isinstance(source, str) or Path(source).name != source or Path(source).suffix.lower() not in SUFFIXES:
            raise InputError('Fichier de preset refusé')
        if type(row.get('panels')) is not int or row.get('panels') not in (1, 2, 3):
            raise InputError('Nombre de panneaux du preset refusé')
        for key in ('panelWidthMm', 'panelHeightMm'):
            value = row.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise InputError('Dimensions du preset refusées')
    return rows


def source_for(preset_id, examples=EXAMPLES, catalog=None):
    matches = [row for row in load_catalog(catalog) if row.get('id') == preset_id]
    if len(matches) != 1:
        raise InputError('Preset de motif inconnu')
    preset = matches[0]
    path = (Path(examples) / preset['source']).resolve()
    if path.parent != Path(examples).resolve() or not path.is_file():
        raise InputError('Fichier de preset introuvable')
    return preset, path


def open_preset(folder, preset_id):
    row = find_entry(kind='preset', legacy_id=preset_id)
    return open_motif(folder, row['id'])
