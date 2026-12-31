"""Mesh convergence of the elementwise Gauss-point von Mises envelope at each cycle endpoint."""

import re

import numpy as np
import shapely

from .mechanical_results import von_mises

RELATIVE = 0.05
UNLOADED_MPA = 0.1
PHASES = ("loaded", "unloaded")
HEADER = re.compile(
    r"^ stresses \(elem, integ\.pnt\.,sxx,syy,szz,sxy,sxz,syz\) for set PLATE and time +([^\s]+)[ \t]*$", re.M
)


def extract(text, mesh):
    """Return no result for missing, repeated or malformed integration points."""
    vertices = np.asarray([[mesh["nodes"][str(tag)][:2] for tag in tri] for tri in mesh["triangles"]])
    fields = {}
    peaks = {}
    try:
        for header in HEADER.finditer(text):
            time = float(header[1])
            if time not in (1, 2):
                return None
            phase = PHASES[int(time) - 1]
            if phase in fields:
                return None
            start = header.end()
            while start < len(text) and text[start].isspace():
                start += 1
            end = text.find("\n\n", start)
            block = text[start : end if end >= 0 else len(text)]
            tensor = np.full((len(vertices), 9, 6), np.nan)
            for line in block.splitlines():
                words = line.split()
                if len(words) not in (8, 9):
                    return None
                elem, point = map(int, words[:2])
                if not (1 <= elem <= len(vertices) and 1 <= point <= 9):
                    return None
                slot = tensor[elem - 1, point - 1]
                if not np.isnan(slot[0]):
                    return None
                slot[:] = words[2:8]
                if not np.isfinite(slot).all():
                    return None
            if not np.isfinite(tensor).all():
                return None
            vm = von_mises(tensor.reshape(-1, 6)).reshape(-1, 9)
            if not np.isfinite(vm).all():
                return None
            idx, pt = np.unravel_index(vm.argmax(), vm.shape)
            fields[phase] = vm.max(axis=1)
            peaks[phase] = dict(
                peak_MPa=float(vm[idx, pt]),
                element=int(idx + 1),
                gauss_point=int(pt + 1),
                element_center_mm=vertices[idx].mean(axis=0).tolist(),
            )
    except (ValueError, OverflowError):
        return None
    if fields.keys() != set(PHASES):
        return None
    return dict(polygons=shapely.polygons(vertices), values=np.column_stack([fields[p] for p in PHASES]), peaks=peaks)


def restrict(field, region):
    """Clip the piecewise-constant envelope to a common physical region before comparison."""
    polygons = shapely.intersection(field["polygons"], region)
    keep = shapely.area(polygons) > 0
    if not np.any(keep):
        raise ValueError("Aucune surface métallique dans la zone de comparaison.")
    values = field["values"][keep]
    peaks = {phase: {"peak_MPa": float(values[:, i].max())} for i, phase in enumerate(PHASES)}
    return dict(polygons=polygons[keep], values=values, peaks=peaks)


def compare(coarse, fine):
    """Integrate squared envelope differences on the actual intersection of the meshes."""
    a, b = coarse["polygons"], fine["polygons"]
    tree = shapely.STRtree(b)
    squared = np.zeros(2)
    covered = 0.0
    for start in range(0, len(a), 256):
        src, dst = tree.query(a[start : start + 256], predicate="intersects")
        src += start
        area = shapely.area(shapely.intersection(a[src], b[dst]))
        delta = coarse["values"][src] - fine["values"][dst]
        squared += area @ (delta**2)
        covered += area.sum()
    areas = shapely.area(b)
    if covered <= 0 or not np.allclose([shapely.area(a).sum(), areas.sum()], covered, rtol=1e-8, atol=1e-8):
        return None
    rms = np.sqrt(squared / covered)
    reference = np.sqrt(areas @ (fine["values"] ** 2) / areas.sum())
    checks = {}
    for i, phase in enumerate(PHASES):
        peak = fine["peaks"][phase]["peak_MPa"]
        change = abs(peak - coarse["peaks"][phase]["peak_MPa"])
        limits = (RELATIVE * peak, RELATIVE * reference[i]) if i == 0 else (UNLOADED_MPA, UNLOADED_MPA)
        checks[phase] = dict(
            peak_change_MPa=change,
            field_rms_error_MPa=float(rms[i]),
            peak_limit_MPa=float(limits[0]),
            field_limit_MPa=float(limits[1]),
            passed=bool(change <= limits[0] and rms[i] <= limits[1]),
        )
    return checks
