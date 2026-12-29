"""Versioned, strict experimental mechanical cases. mm / N / MPa / s."""
from dataclasses import InitVar, asdict, dataclass, field
from hashlib import sha256
import json
import math
import os
import uuid
from pathlib import Path

from .model import FutureSchema, InputError
from .units import gravity_traction_N_mm2


def number(value, name, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise InputError(f"{name}: nombre fini requis")
    if minimum is not None and value < minimum or maximum is not None and value > maximum:
        raise InputError(f"{name}: valeur hors intervalle")
    return float(value)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def file_digest(path):
    result = sha256()
    with Path(path).open('rb') as stream:
        while block := stream.read(1024*1024):
            result.update(block)
    return result.hexdigest()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise InputError(f"Clé JSON dupliquée : {key}")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(), object_pairs_hook=unique)


def _replace_durably(temporary, path, data):
    """Write, flush to disk, then rename: after a crash the file is either the old or the new one, whole.

    Without the fsync, a power cut after the rename can leave an empty file on
    file systems that delay allocation."""
    with temporary.open('wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def write_json(path, value):
    path = Path(path)
    encoded = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    temporary = path.with_name(path.name + '.tmp-' + uuid.uuid4().hex)
    try:
        _replace_durably(temporary, path, encoded.encode())
    finally:
        temporary.unlink(missing_ok=True)


def copy_atomic(source, dest):
    """Copy bytes via a temporary file so a crash cannot leave a short destination."""
    source, dest = Path(source), Path(dest)
    temporary = dest.with_name(dest.name + '.tmp-' + uuid.uuid4().hex)
    try:
        _replace_durably(temporary, dest, source.read_bytes())
    finally:
        temporary.unlink(missing_ok=True)


def schema_of(data, *, kind, version):
    if not isinstance(data, dict):
        raise InputError('Document objet requis', code='schema')
    found = data.get('schema_version')
    if isinstance(found, bool) or not isinstance(found, int):
        raise InputError('schema_version : entier requis', code='schema')
    if found > version:
        raise FutureSchema(f'Version future conservée ({found}). Elle n’est pas remplacée par une copie plus ancienne.')
    if found != version or data.get('kind') != kind:
        raise InputError('Version ou type de document non pris en charge', code='schema')
    return data


def require_keys(data, keys):
    missing = [key for key in keys if key not in data]
    if missing:
        raise InputError('Clés requises absentes : ' + ', '.join(missing), code='schema')


CASE_IDENTITY = ('width_mm', 'height_mm', 'thickness_mm', 'support', 'loads', 'material', 'units', 'source_coordinates')


def case_identity(data):
    if not isinstance(data, dict):
        raise InputError('Cas absent', code='schema')
    require_keys(data, CASE_IDENTITY)
    return {key: data[key] for key in CASE_IDENTITY}


def strict(cls, data):
    if not isinstance(data, dict):
        raise InputError(f"{cls.__name__}: objet requis")
    try:
        return cls(**data)
    except TypeError as exc:
        raise InputError(f"{cls.__name__}: {exc}") from exc


@dataclass(frozen=True)
class Material:
    name: str = 'Acier élastique générique expérimental'
    E_MPa: float = 210000.0
    poisson: float = 0.3
    density_kg_m3: float = 7850.0
    qualification: str = 'experimental'
    yield_strength_MPa: float | None = None
    yield_strength_source: str | None = None
    yield_thickness_min_mm: float | None = None
    yield_thickness_max_mm: float | None = None
    # Nuance déclarée (S355J2W…). Hors des empreintes (asdict) des cas et des dossiers déjà
    # gelés : la limite élastique et sa source, qui y entrent, portent déjà la nuance.
    grade: InitVar[str | None] = None

    def __post_init__(self, grade):
        if grade is not None and (not isinstance(grade, str) or not grade.strip() or len(grade) > 40):
            raise InputError('Nuance : texte court requis (40 caractères maximum)')
        object.__setattr__(self, 'grade', grade)
        if not isinstance(self.name, str) or not self.name.strip() or self.qualification != 'experimental':
            raise InputError('Matériau expérimental nommé requis ; qualification physique non prise en charge')
        number(self.E_MPa, 'E_MPa', 1e-12)
        number(self.poisson, 'poisson', -0.99, 0.499)
        number(self.density_kg_m3, 'density_kg_m3', 1e-12)
        details = (self.yield_strength_source, self.yield_thickness_min_mm, self.yield_thickness_max_mm)
        if self.yield_strength_MPa is None:
            if any(v is not None for v in details):
                raise InputError('Compléter la limite élastique et sa source, ou effacer les données de résistance')
        else:
            number(self.yield_strength_MPa, 'yield_strength_MPa', 1e-12)
            if not isinstance(self.yield_strength_source,str) or not self.yield_strength_source.strip() or len(self.yield_strength_source)>2000:
                raise InputError('Une source explicite de la limite élastique est requise (2 000 caractères maximum)')
            number(self.yield_thickness_min_mm, 'yield_thickness_min_mm', 1e-6)
            number(self.yield_thickness_max_mm, 'yield_thickness_max_mm', self.yield_thickness_min_mm)

    def to_dict(self):
        data = asdict(self)
        if self.grade is not None:
            data['grade'] = self.grade
        return data


# Nuances courantes : limite d'élasticité minimale ReH (MPa) par plage d'épaisseur nominale,
# chaque plage allant de la borne précédente (exclue) à la sienne (incluse). Valeurs
# normatives minimales, à confirmer par le certificat matière (EN 10204 3.1) de la tôle
# livrée par Oxymax. Proposées à l'utilisateur, jamais appliquées sans sa confirmation.
STEEL_GRADES = {
    'S355J2W': ('EN 10025-5:2019', ((16, 355), (40, 345), (63, 335), (80, 325), (100, 315))),
    'S355J2WP': ('EN 10025-5:2019', ((12, 355),)),
    'S235J2W': ('EN 10025-5:2019', ((16, 235), (40, 225), (63, 215), (80, 215), (100, 215))),
    'S355JR': ('EN 10025-2:2019', ((16, 355), (40, 345), (63, 335), (80, 325), (100, 315))),
    'S235JR': ('EN 10025-2:2019', ((16, 235), (40, 225), (63, 215), (80, 215), (100, 215))),
}
# La norme ne borne la première plage que par le haut ; Material exige une borne basse positive.
GRADE_THICKNESS_FLOOR_MM = 0.5


def grade_yield(grade, thickness_mm):
    """Champs de résistance d'une nuance du catalogue à cette épaisseur, source citée ; None hors des plages."""
    if grade not in STEEL_GRADES:
        raise InputError(f'Nuance absente du catalogue : {grade}')
    thickness = number(thickness_mm, 'thickness_mm', 1e-6)
    standard, bands = STEEL_GRADES[grade]
    low = GRADE_THICKNESS_FLOOR_MM
    for high, value in bands:
        if thickness <= high:
            scope = f't ≤ {high:g} mm' if low == GRADE_THICKNESS_FLOOR_MM else f'{low:g} < t ≤ {high:g} mm'
            return {'grade': grade, 'yield_strength_MPa': float(value),
                    'yield_strength_source': f'{standard}, {grade}, ReH minimale pour {scope} ; '
                                             'valeur normative à confirmer par le certificat matière d’Oxymax',
                    'yield_thickness_min_mm': low, 'yield_thickness_max_mm': float(high)}
        low = float(high)
    return None


@dataclass(frozen=True)
class Loads:
    pressure_MPa: float = 0.0  # Positive along mechanical +Z; applied only on metal.
    gravity_m_s2: tuple = (0.0, 0.0, 0.0)
    application: str = 'unspecified'
    cycles: int | None = None

    def __post_init__(self):
        number(self.pressure_MPa, 'pressure_MPa')
        if not isinstance(self.gravity_m_s2, (tuple, list)) or len(self.gravity_m_s2) != 3:
            raise InputError('gravity_m_s2: vecteur de trois composantes requis')
        object.__setattr__(self, 'gravity_m_s2', tuple(number(x, 'gravity_m_s2') for x in self.gravity_m_s2))
        if not self.pressure_MPa and not any(self.gravity_m_s2):
            raise InputError('Une charge non nulle est requise')
        if self.application not in ('unspecified', 'single_static', 'repeated'):
            raise InputError('Application de charge inconnue')
        if self.cycles is not None and (self.application!='repeated' or type(self.cycles) is not int or self.cycles<1 or self.cycles>10**12):
            raise InputError('Nombre de cycles : entier positif, uniquement pour un chargement répété (maximum 10¹²)')


@dataclass(frozen=True)
class MeshSettings:
    size_mm: float = 15.0
    local_size_mm: float | None = None
    refine_distance_mm: float = 20.0
    algorithm: int = 6
    max_triangles: int = 200000
    timeout_seconds: float = 120.0
    levels: int = 3
    max_levels: int = 4
    size_source_policy: str = 'legacy'
    contour_order: str = 'source'
    contour_detail: str = 'exact'

    def __post_init__(self):
        if self.contour_detail not in ('exact', 'simplified_v1'):
            raise InputError('Détail des contours inconnu')
        if self.contour_order not in ('source', 'canonical_v1'):
            raise InputError('Ordre des contours inconnu')
        if self.size_source_policy not in ('legacy', 'background_field'):
            raise InputError('Politique de taille Gmsh inconnue')
        if self.size_source_policy == 'background_field' and self.local_size_mm is None:
            raise InputError('Le champ de taille explicite exige local_size_mm')
        number(self.size_mm, 'size_mm', 1e-4)
        if self.local_size_mm is not None:
            number(self.local_size_mm, 'local_size_mm', 1e-4, self.size_mm)
        number(self.refine_distance_mm, 'refine_distance_mm', 1e-4)
        number(self.timeout_seconds, 'mesh.timeout_seconds', 0.1, 3600)
        if type(self.algorithm) is not int or self.algorithm not in (5, 6):
            raise InputError('Algorithme Gmsh supporté : 5 ou 6')
        if type(self.max_triangles) is not int or not 1 <= self.max_triangles <= 2000000:
            raise InputError('max_triangles doit être un entier entre 1 et 2000000')
        if type(self.levels) is not int or type(self.max_levels) is not int or not 3 <= self.levels <= self.max_levels <= 4:
            raise InputError('Une étude utilise trois niveaux et au plus un quatrième')

    def to_dict(self):
        data = asdict(self)
        # Historical cases and variant signatures keep their exact JSON contract.
        if self.size_source_policy == 'legacy':
            data.pop('size_source_policy')
        if self.contour_order == 'source':
            data.pop('contour_order')
        if self.contour_detail == 'exact':
            data.pop('contour_detail')
        return data


# Third study level of the densest catalog panel: 3.4 GiB peak in CalculiX (49 198 triangles).
PERFORATED_MEMORY_MB = 4096


def perforated_mesh(size_mm=50.0):
    """Mesh of a new project: sizes set by distance to the cuts, not by the length of drawn segments."""
    return MeshSettings(size_mm=size_mm, local_size_mm=size_mm / 4, size_source_policy='background_field',
                        contour_detail='simplified_v1')


@dataclass(frozen=True)
class Resources:
    cpus: float = 2.0
    memory_mb: int = 3072
    timeout_seconds: float = 360.0

    def __post_init__(self):
        number(self.cpus, 'cpus', 0.1, 64)
        number(self.timeout_seconds, 'solver.timeout_seconds', 1, 86400)
        if type(self.memory_mb) is not int or not 512 <= self.memory_mb <= 262144:
            raise InputError('memory_mb: entier entre 512 et 262144 requis')


def validate_aster_postprocessing(value):
    if value not in ('auto', 'force'):
        raise InputError('Raffinement Code_Aster : auto ou force requis')


@dataclass(frozen=True)
class MechanicalCase:
    name: str
    source: str
    width_mm: float
    height_mm: float
    thickness_mm: float
    support: str
    loads: Loads
    material: Material = field(default_factory=Material)
    mesh: MeshSettings = field(default_factory=MeshSettings)
    resources: Resources = field(default_factory=Resources)
    schema_version: int = 1
    units: str = 'mm,N,MPa,s'
    source_coordinates: str = 'svg_y_down'
    source_sha256: str | None = None
    provenance: str = 'experimental'
    aster_postprocessing: str = 'auto'

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version != 1 or self.units != 'mm,N,MPa,s':
            raise InputError('Version ou unités du cas non supportées')
        validate_aster_postprocessing(self.aster_postprocessing)
        if self.source_coordinates != 'svg_y_down':
            raise InputError('La source normalisée doit utiliser le repère SVG Y vers le bas')
        if not isinstance(self.name, str) or not self.name.strip() or not isinstance(self.source, str) or not self.source:
            raise InputError('Nom et source requis')
        if not isinstance(self.provenance, str):
            raise InputError('provenance: texte requis')
        for key, kind in (('loads', Loads), ('material', Material), ('mesh', MeshSettings), ('resources', Resources)):
            if not isinstance(getattr(self, key), kind):
                raise InputError(f'{key}: objet {kind.__name__} requis')
        for key in ('width_mm', 'height_mm', 'thickness_mm'):
            number(getattr(self, key), key, 1e-6)
        if self.support not in ('clamped_bottom', 'clamped_perimeter', 'simply_supported_perimeter'):
            raise InputError('Appui non supporté')
        if self.source_sha256 is not None and (not isinstance(self.source_sha256, str) or len(self.source_sha256) != 64 or any(x not in '0123456789abcdef' for x in self.source_sha256)):
            raise InputError('source_sha256 invalide')

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise InputError('Cas JSON objet requis')
        data = dict(data)
        for key, kind in (('loads', Loads), ('material', Material), ('mesh', MeshSettings), ('resources', Resources)):
            if key in data:
                data[key] = strict(kind, data[key])
        return strict(cls, data)

    @classmethod
    def load(cls, path):
        path = Path(path).resolve()
        case = cls.from_dict(read_json(path))
        source = (path.parent / case.source).resolve()
        if not source.is_file():
            raise InputError(f'Source absente : {source}')
        if case.source_sha256 and file_digest(source) != case.source_sha256:
            raise InputError('La source ne correspond plus à son empreinte')
        return case, source

    def to_dict(self):
        data = {**asdict(self), 'mesh': self.mesh.to_dict()}
        if self.aster_postprocessing == 'auto':
            data.pop('aster_postprocessing')
        return data

    def validate_solver(self, solver):
        if solver != 'aster' and self.aster_postprocessing != 'auto':
            raise InputError('Le raffinement renforcé est réservé à Code_Aster ; sélectionner auto pour CalculiX')

    def surface_traction(self):
        # kg/m³ × mm × 1e-9 × m/s² = N/mm². Avoid tonne/mm³ in the case API.
        force = gravity_traction_N_mm2(self.thickness_mm, self.material.density_kg_m3, self.loads.gravity_m_s2)
        force[2] += self.loads.pressure_MPa
        if not any(force):
            raise InputError('Les charges se compensent exactement ; cas nul non supporté')
        return force


def read_geometry(case, source):
    from shapely import wkt
    from shapely.geometry import Polygon, box, LineString
    from .svg import read_svg
    from .dxf import read_dxf
    suffix = Path(source).suffix.lower()
    if suffix == '.svg':
        geometry = read_svg(source, case.width_mm, case.height_mm)
    elif suffix == '.dxf':
        geometry = read_dxf(source, case.height_mm)
    elif suffix == '.wkt':
        geometry = wkt.loads(Path(source).read_text())
    else:
        raise InputError('Mécanique : source SVG, DXF ou WKT normalisée requise')
    if not isinstance(geometry, Polygon) or geometry.is_empty or not geometry.is_valid:
        raise InputError('Le calcul requiert une seule région métallique valide et connexe')
    bounds = box(0, 0, case.width_mm, case.height_mm)
    tolerance = max(case.width_mm, case.height_mm) * 1e-9
    if not bounds.buffer(tolerance).covers(geometry):
        raise InputError('Géométrie hors des dimensions du cas')
    support = (LineString([(0, case.height_mm), (case.width_mm, case.height_mm)])
               if case.support == 'clamped_bottom' else bounds.exterior)
    if not geometry.exterior.buffer(tolerance).covers(support):
        raise InputError('Bord d’appui absent ou interrompu : le maintien idéal ne correspond pas au métal')
    return geometry
