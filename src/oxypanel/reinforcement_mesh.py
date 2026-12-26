"""Mesh sizing plan, model simplification, and Gmsh triangle probing for reinforcement search.

Extracted from ``reinforcement_search.py`` (Roadmap L2 / R3) with zero behaviour change.
"""

import math
import tempfile
from dataclasses import replace
from pathlib import Path

from .model import InputError

# The mechanical model drops boundary vertices within this distance of the drawn contour.
# Catalogue drawings carry thousands of sub-0.1 mm, nearly collinear segments: Gmsh turns
# them into slivers (minimum angle near 1e-6°) and the refinement fallback then exceeds the
# triangle limit (818 565 triangles on the 900 x 1800 mm `atelier-ramures`). The cut
# geometry, the proposal and the analysis keep the exact contour.
MODEL_SIMPLIFY_MM = 0.01
# Search runs size their mesh from the requested size alone, as the bench cases do. The
# project's "legacy" policy also follows the short contour segments inward: on
# `atelier-ramures` it gives 53 083 triangles at 9.5 mm against 21 475 here.
SIZE_SOURCE_POLICY = "background_field"

# Triangles per run: about k x metal area / h², a first guess only. k ranged from 2.6 to 4.7
# on the bench and reached 7.5 at 9.5 mm on `atelier-ramures`, so a real search counts the
# triangles of each planned mesh with Gmsh before any calculation (``mesh_counter``).
TRIANGLES_PER_AREA = 4.0
# Lowest k observed: the first size probed, so measuring never starts finer than needed.
TRIANGLES_PER_AREA_MIN = 2.5
# On the bench, 35 000 triangles took 43 s and 70 000 took 126 s with CalculiX 2.20 on 2 CPUs.
MESH_BUDGETS = {"screen": 30000, "verify": 60000, "confirm": 120000}
# CalculiX held about 2.9 GiB for 53 083 triangles on `atelier-ramures`: the case memory caps
# the triangles of every run (3 072 MB by default in a project, 5 000 MB on the bench).
MB_PER_THOUSAND_TRIANGLES = 60.0
MAX_PROBES = 4
MESH_LIMITS = {"screen": (2.0, 20.0), "verify": (1.0, 20.0), "confirm": (1.0, 20.0)}
MESH_LABELS = {"screen": "criblage", "verify": "vérification", "confirm": "confirmation"}


def search_mesh(mesh, size_mm):
    """Mesh settings of every search run at ``size_mm``."""
    return replace(mesh, size_mm=float(size_mm), local_size_mm=float(size_mm), size_source_policy=SIZE_SOURCE_POLICY)


def model_geometry(geometry):
    """Geometry handed to the mesher: the contour within ``MODEL_SIMPLIFY_MM``."""
    simple = geometry.simplify(MODEL_SIMPLIFY_MM, preserve_topology=True)
    if simple.is_empty or not simple.is_valid or simple.geom_type != geometry.geom_type:
        return geometry
    return simple


def _half_up(value):
    return math.ceil(2 * value - 1e-9) / 2


def triangle_budget(stage, max_triangles, memory_mb):
    return int(min(MESH_BUDGETS[stage], 0.9 * max_triangles, 1000 * 0.9 * memory_mb / MB_PER_THOUSAND_TRIANGLES))


def mesh_counter(case, geometry, work):
    """Triangles of the solver's own mesh of ``geometry`` at a given size, without solving."""
    from .mechanical import make_mesh

    model = model_geometry(geometry)

    def count(size_mm):
        with tempfile.TemporaryDirectory(prefix="maillage-", dir=work) as folder:
            source = Path(folder) / "source.wkt"
            source.write_text(model.wkt)
            probe = replace(case, mesh=search_mesh(case.mesh, size_mm))
            try:
                mesh, _ = make_mesh(probe, source, Path(folder))
            except InputError:
                # Over the triangle limit or no acceptable mesh at this size: try coarser.
                return case.mesh.max_triangles + 1
            return int(mesh["quality"]["triangles"])

    return count


def mesh_plan(metal_area_mm2, requested, max_triangles, memory_mb=3072, count=None):
    """Mesh sizes no finer than the triangle budget of each stage allows.

    ``requested`` maps "screen", "verify" and optionally "confirm" to a size in mm. A size
    is only ever made coarser, never finer, and every change is reported. ``count(size)``,
    when given, meshes the panel and returns its triangles: a size is then kept only once
    its real mesh fits. Raises before any calculation if a stage cannot fit within its
    size limits."""
    sizes, adjustments, measured = {}, [], {}
    for stage, size in requested.items():
        budget = triangle_budget(stage, max_triangles, memory_mb)
        low, high = MESH_LIMITS[stage]
        k = TRIANGLES_PER_AREA_MIN if count else TRIANGLES_PER_AREA
        needed = max(size, _half_up(math.sqrt(k * metal_area_mm2 / budget)))
        if count:
            for _ in range(MAX_PROBES):
                if needed > high:
                    break
                if needed not in measured:
                    measured[needed] = count(needed)
                if measured[needed] <= budget:
                    break
                needed = _half_up(needed * math.sqrt(measured[needed] / budget) * 1.02)
            else:
                needed = high + 1  # still over budget after every probe
        if needed > high:
            raise InputError(
                f"Panneau trop grand pour la recherche : la maille de {MESH_LABELS[stage]} devrait dépasser "
                f"{high:g} mm pour rester sous {budget} triangles ({metal_area_mm2 / 1e6:.2f} m² de métal). "
                "Augmentez la mémoire du calcul ou réduisez le panneau."
            )
        sizes[stage] = needed
        if needed > size:
            adjustments.append(
                {
                    "stage": stage,
                    "requested_mm": size,
                    "used_mm": needed,
                    "triangle_budget": budget,
                    "triangles": measured.get(needed),
                    "message": f"Maille de {MESH_LABELS[stage]} portée de {size:g} à {needed:g} mm "
                    f"({budget} triangles au plus pour {metal_area_mm2 / 1e6:.2f} m² de métal).",
                }
            )
    if "confirm" in sizes and sizes["confirm"] >= sizes["verify"]:
        adjustments = [item for item in adjustments if item["stage"] != "confirm"]
        adjustments.append(
            {
                "stage": "confirm",
                "requested_mm": requested["confirm"],
                "used_mm": None,
                "triangle_budget": triangle_budget("confirm", max_triangles, memory_mb),
                "triangles": None,
                "message": "Confirmation sur maille plus fine abandonnée : elle ne serait pas plus fine que la vérification.",
            }
        )
        del sizes["confirm"]
    return {
        "metal_area_mm2": metal_area_mm2,
        "triangles_per_area": TRIANGLES_PER_AREA,
        "memory_mb": memory_mb,
        "measured_triangles": {f"{size:g}": n for size, n in measured.items()},
        "model_simplify_mm": MODEL_SIMPLIFY_MM,
        "size_source_policy": SIZE_SOURCE_POLICY,
        "requested_mm": dict(requested),
        "used_mm": sizes,
        "adjustments": adjustments,
    }
