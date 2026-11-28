"""Verified numeric equivalence for comparison, without rewriting legacy identities."""
import math
from pathlib import Path
from shapely import normalize
from .mechanical_case import MechanicalCase, case_identity, digest, file_digest, read_geometry, read_json
from .model import InputError


def _numbers(value):
    # Exact equality only: no tolerance, rounding, or conversion of text/bools.
    if isinstance(value, dict):
        return {key:_numbers(item) for key,item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_numbers(item) for item in value]
    if isinstance(value, float):
        if not math.isfinite(value):
            raise InputError('Nombre physique non fini')
        return int(value) if value.is_integer() else value
    return value


def numeric_physical_digest(case, geometry):
    return digest({'scheme':'normalized_numbers_v1',
                   'geometry_wkb':normalize(geometry).wkb_hex,
                   **_numbers(case_identity(case.to_dict()))})


def _local(root, relative):
    if not isinstance(relative, str) or not relative or Path(relative).is_absolute() or '..' in Path(relative).parts:
        raise InputError('Chemin de preuve physique refusé')
    path=(root/relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise InputError('Preuve physique hors de l’étude')
    return path


def _verified_identity(folder, study):
    from .mechanical import physical_digest
    from .mechanical_study import verified_json
    if not study.get('runs'):
        raise InputError('Étude sans preuve physique')
    level=_local(Path(folder), study['runs'][0]['directory'])
    run=verified_json(level,'run.json')
    saved=verified_json(level,'case.json')
    source=_local(level,saved.get('source'))
    files=read_json(level/'manifest.json')['files']
    if files.get(saved['source']) != file_digest(source) or not saved.get('source_sha256'):
        raise InputError('Source physique absente du manifeste ou sans empreinte')
    case, loaded_source=MechanicalCase.load(level/'case.json')
    if source != loaded_source:
        raise InputError('Source physique ambiguë')
    geometry=read_geometry(case,source)
    # Bind reconstructed geometry and typed physical parameters to every
    # historical identity involved; a matching canonical hash alone is insufficient.
    expected=physical_digest(case,geometry)
    study_case=MechanicalCase.from_dict(study.get('case'))
    run_case=MechanicalCase.from_dict(run.get('case'))
    if (study.get('physical_sha256') != expected or run.get('physical_sha256') != expected
            or physical_digest(study_case,geometry) != expected
            or physical_digest(run_case,geometry) != expected):
        raise InputError('Preuves physiques incompatibles avec les empreintes historiques')
    return numeric_physical_digest(case,geometry)


def study_compatibility(folder_a,a,folder_b,b):
    if a['physical_sha256'] == b['physical_sha256']:
        return {'scheme':'legacy_sha256','sha256':a['physical_sha256']}
    left=_verified_identity(folder_a,a)
    right=_verified_identity(folder_b,b)
    if left != right:
        raise InputError('Études incompatibles : géométrie, matière, épaisseur, appuis ou charges différents')
    return {'scheme':'normalized_numbers_v1','sha256':left,
            'historical_sha256':[a['physical_sha256'],b['physical_sha256']],
            'evidence':'typed cases and preserved sources verified against manifests and historical physical identities'}
