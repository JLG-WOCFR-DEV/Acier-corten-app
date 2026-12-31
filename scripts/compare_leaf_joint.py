"""Cross mesh and arc refinement on the two R1 fillets under upright self-weight."""

import argparse
from pathlib import Path

from shapely import affinity

from study_leaf_root import ROOT_WINDOW, pilot_geometry
from oxypanel import stress_convergence
from oxypanel.mechanical_case import file_digest, read_json, write_json


def verified_field(reference, folder, level, segments, radius, neck_width=2.0):
    row = read_json(folder / "result.json")
    dat = "decharge/calculix/panel.dat"
    if (
        row["parent_mesh_sha256"] != reference["levels"][level]["source_mesh_sha256"]
        or row["source_run_sha256"] != reference["source_run_sha256"]
        or row["solver_image_id"] != reference["solver_image_id"]
        or row["segments_per_quarter"] != segments
        or row.get("fillet_radius_mm", 1) != radius
        or row.get("neck_width_mm", 2) != neck_width
        or file_digest(folder / "mesh.json") != row["mesh_sha256"]
        or file_digest(folder / "cycle" / dat) != row["artifacts_sha256"][dat]
        or not all(row["phases"][phase]["force_balanced"] for phase in stress_convergence.PHASES)
    ):
        raise ValueError(f"Provenance ou équilibre invalide pour le niveau {level}, {segments} cordes.")
    field = stress_convergence.extract((folder / "cycle" / dat).read_text(), read_json(folder / "mesh.json"))
    if field is None:
        raise ValueError("Champ de contraintes incomplet.")
    local = stress_convergence.restrict(field, ROOT_WINDOW)
    if local["peaks"] != row["root_peaks"]:
        raise ValueError("Pic local incompatible avec le bilan.")
    return row, field, local


def compare_sensitivity(reference, folders, variants):
    cases = []
    paths = iter(folders)
    for radius, width in variants:
        meshes = []
        fields = []
        for level in (3, 4):
            row, full, local = verified_field(reference, next(paths), level, 48, radius, width)
            peak = full["peaks"]["loaded"]
            if peak["peak_MPa"] != local["peaks"]["loaded"]["peak_MPa"]:
                raise ValueError("Le pic du panneau est sorti de la fenêtre du raccord.")
            meshes.append(
                dict(
                    level=level,
                    triangles=row["triangles"],
                    loaded=peak,
                    mesh_sha256=row["mesh_sha256"],
                    dat_sha256=row["artifacts_sha256"]["decharge/calculix/panel.dat"],
                )
            )
            fields.append(local)
        checks = stress_convergence.compare(*fields)
        if checks is None:
            raise ValueError("Les deux maillages ne couvrent pas le même raccord.")
        cases.append(dict(meshes=meshes, mesh_checks=checks))
    return cases


def compare_campaign(reference, folders):
    cases = {}
    fields = {}
    # The 48-chord polygon is contained in both metal domains. Use the same
    # metal area for the RMS, and retain each mesh's native root peak.
    common = ROOT_WINDOW.intersection(affinity.affine_transform(pilot_geometry(True, 48), [1, 0, 0, -1, 0, 400]))
    for (level, segments), folder in zip(((3, 24), (3, 48), (4, 24), (4, 48)), folders, strict=True):
        row, field, local = verified_field(reference, folder, level, segments, 1)
        key = f"L{level}-{segments}"
        fields[key] = stress_convergence.restrict(field, common)
        fields[key]["peaks"] = local["peaks"]
        cases[key] = dict(
            triangles=row["triangles"],
            mesh_sha256=row["mesh_sha256"],
            dat_sha256=row["artifacts_sha256"]["decharge/calculix/panel.dat"],
            root_peaks=local["peaks"],
        )
    comparisons = {}
    for a, b in (("L3-24", "L3-48"), ("L4-24", "L4-48"), ("L3-24", "L4-24"), ("L3-48", "L4-48"), ("L3-24", "L4-48")):
        checks = stress_convergence.compare(fields[a], fields[b])
        if checks is None:
            raise ValueError("Couverture de la zone commune incohérente.")
        comparisons[f"{a}/{b}"] = checks
    return dict(
        relative_tolerance=stress_convergence.RELATIVE,
        unloaded_absolute_tolerance_MPa=stress_convergence.UNLOADED_MPA,
        rms_common_area_mm2=common.area,
        root_window_mm=ROOT_WINDOW.bounds,
        solver_image_id=reference["solver_image_id"],
        source_run_sha256=reference["source_run_sha256"],
        cases=cases,
        comparisons=comparisons,
        converged=joint_passes(comparisons),
    )


def joint_passes(comparisons):
    # Both single-axis refinements ending at the finest case must pass as
    # well as the diagonal, where opposite signed errors could cancel.
    return all(
        comparisons[f"{prior}/L4-48"][phase]["passed"]
        for prior in ("L3-24", "L4-24", "L3-48")
        for phase in stress_convergence.PHASES
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="study.json de la campagne R1 à cinq niveaux")
    parser.add_argument("folders", type=Path, nargs=4, help="L3-24 L3-48 L4-24 L4-48")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_json(args.output, compare_campaign(read_json(args.reference), args.folders))
