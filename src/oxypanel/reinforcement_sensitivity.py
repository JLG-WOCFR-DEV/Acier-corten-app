"""Elastic strain-energy sensitivity derived from stresses already extracted by the solver (Roadmap K3).

In linear elasticity under fixed load, the compliance sensitivity with respect to adding
local material stiffness is proportional to the local elastic strain-energy density ``W``.
No solver deck or frozen FEM routine is modified: ``W`` is computed strictly from
``fields.json`` and ``mesh.json`` already produced by CalculiX (9 Gauss points per S6
shell triangle) or Code_Aster (DKT membrane forces and bending moments per node).
"""

import numpy as np


def strain_energy_density_3d(stress_vectors, e_mpa, poisson):
    """Isotropic 3D elastic strain-energy density W (mJ/mm³ = MPa) from [sxx, syy, szz, sxy, sxz, syz]."""
    arr = np.asarray(stress_vectors, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != 6 or not np.isfinite(arr).all():
        raise ValueError("Contraintes 3D incomplètes ou non finies.")
    if not (e_mpa > 0.0 and -0.99 < poisson < 0.499):
        raise ValueError("Propriétés élastiques hors domaine.")
    sx, sy, sz, sxy, sxz, syz = arr.T
    raw = (
        sx * sx
        + sy * sy
        + sz * sz
        - 2.0 * poisson * (sx * sy + sy * sz + sz * sx)
        + 2.0 * (1.0 + poisson) * (sxy * sxy + sxz * sxz + syz * syz)
    ) / (2.0 * e_mpa)
    return np.maximum(0.0, raw)


def strain_energy_density_dkt(dkt_vectors, thickness_mm, e_mpa, poisson):
    """Through-thickness average strain-energy density W (mJ/mm³) from DKT [NXX, NYY, NXY, MXX, MYY, MXY, QX, QY]."""
    arr = np.asarray(dkt_vectors, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != 8 or not np.isfinite(arr).all():
        raise ValueError("Efforts DKT incomplets ou non finis.")
    if not (thickness_mm > 0.0 and e_mpa > 0.0 and -0.99 < poisson < 0.499):
        raise ValueError("Propriétés de plaque hors domaine.")
    nxx, nyy, nxy, mxx, myy, mxy = arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3], arr[:, 4], arr[:, 5]
    quad_n = nxx * nxx + nyy * nyy - 2.0 * poisson * nxx * nyy + 2.0 * (1.0 + poisson) * nxy * nxy
    quad_m = mxx * mxx + myy * myy - 2.0 * poisson * mxx * myy + 2.0 * (1.0 + poisson) * mxy * mxy
    w_membrane = quad_n / (2.0 * e_mpa * thickness_mm**2)
    w_bending = 6.0 * quad_m / (e_mpa * thickness_mm**4)
    return np.maximum(0.0, w_membrane + w_bending)


def extract_sensitivity(fields, mesh, *, height_mm, thickness_mm, e_mpa, poisson, solver):
    """Compute element/nodal strain-energy sensitivity field in SVG y-down mm, or None if unavailable."""
    stress = (fields or {}).get("stresses") or {}
    values = stress.get("values") or {}
    components = stress.get("components")
    if not values or not components:
        return None

    if solver == "calculix" and components == ["sxx", "syy", "szz", "sxy", "sxz", "syz"]:
        triangles = (mesh or {}).get("triangles") or []
        mesh_nodes = (mesh or {}).get("nodes") or {}
        if not triangles or not mesh_nodes:
            return None
        coords = np.empty((len(triangles), 2), dtype=float)
        gauss = []
        for idx, tri in enumerate(triangles, 1):
            pts = [mesh_nodes[str(tag)] for tag in tri]
            coords[idx - 1, 0] = (pts[0][0] + pts[1][0] + pts[2][0]) / 3.0
            coords[idx - 1, 1] = height_mm - (pts[0][1] + pts[1][1] + pts[2][1]) / 3.0
            for gp in range(1, 10):
                key = f"{idx}:{gp}"
                if key not in values:
                    return None
                gauss.append(values[key])
        w_gp = strain_energy_density_3d(gauss, e_mpa, poisson).reshape(len(triangles), 9)
        energy = w_gp.mean(axis=1)
        source = "calculix_gauss"
    elif solver == "aster" and components == ["NXX", "NYY", "NXY", "MXX", "MYY", "MXY", "QX", "QY"]:
        field_nodes = (fields or {}).get("nodes_mm") or {}
        keys = [k for k in values if k in field_nodes]
        if not keys:
            return None
        coords = np.array([[field_nodes[k][0], height_mm - field_nodes[k][1]] for k in keys], dtype=float)
        energy = strain_energy_density_dkt([values[k] for k in keys], thickness_mm, e_mpa, poisson)
        source = "aster_dkt"
    else:
        return None

    if not len(energy) or not np.isfinite(energy).all():
        return None
    peak = float(energy.max())
    if peak <= 0.0:
        return None
    return {"points": coords, "energy": energy, "peak_energy": peak, "source": source}


def rank_sensitivity_regions(points, energy, *, limit=6, spacing=35.0, min_ratio=0.15):
    """Non-maximum-suppressed regions ordered by decreasing strain-energy density."""
    pts = np.asarray(points, dtype=float)
    vals = np.asarray(energy, dtype=float)
    if not len(vals):
        return []
    peak = float(vals.max())
    if peak <= 0.0:
        return []
    order = np.argsort(-vals)
    regions = []
    chosen = []
    for idx in order:
        w = float(vals[idx])
        if w < min_ratio * peak:
            break
        pt = pts[idx]
        if all(np.linalg.norm(pt - c) >= spacing for c in chosen):
            chosen.append(pt)
            regions.append(
                {
                    "position_mm": [round(float(pt[0]), 3), round(float(pt[1]), 3)],
                    "energy_mJ_mm3": round(w, 6),
                    "relative": round(w / peak, 4),
                }
            )
            if len(regions) >= limit:
                break
    return regions


def local_sensitivity_score(tree, energy, peak, point, *, radius_mm=25.0):
    """Normalized [0, 1] peak strain-energy density within ``radius_mm`` of ``point``."""
    if tree is None or peak <= 0.0:
        return 0.0
    indices = tree.query_ball_point(point, r=radius_mm)
    if not indices:
        _, nearest = tree.query(point)
        return float(energy[int(nearest)]) / peak
    return float(energy[indices].max()) / peak
