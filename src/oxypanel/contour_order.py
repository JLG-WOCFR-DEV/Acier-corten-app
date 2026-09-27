"""Versioned contour ordering before the unique SVG-to-mechanical transform."""
from collections import Counter
import hashlib
import shapely
from shapely.geometry import Polygon
from .model import InputError


def _vertices(geometry):
    # Exclude the closing duplicate: moving a ring start must not change counts.
    return Counter(tuple(point) for ring in [geometry.exterior, *geometry.interiors]
                   for point in list(ring.coords)[:-1])


def order_contours(geometry, policy='source'):
    if policy not in ('source', 'canonical_v1'):
        raise InputError('Ordre des contours inconnu')
    if not isinstance(geometry, Polygon) or geometry.is_empty or not geometry.is_valid or geometry.has_z:
        raise InputError('Ordre des contours : un polygone 2D valide non vide est requis')
    ordered = shapely.normalize(geometry) if policy == 'canonical_v1' else geometry
    if (not ordered.equals(geometry) or len(ordered.interiors) != len(geometry.interiors)
            or _vertices(ordered) != _vertices(geometry)):
        raise InputError('La normalisation a modifié la géométrie')
    return ordered, {
        'policy': policy,
        'stage': 'svg_y_down_before_single_y_flip',
        'input_wkb_sha256': hashlib.sha256(geometry.wkb).hexdigest(),
        'ordered_wkb_sha256': hashlib.sha256(ordered.wkb).hexdigest(),
        'shapely_version': shapely.__version__,
        'geos_version': shapely.geos_version_string,
        'geometry_unchanged': True,
    }
