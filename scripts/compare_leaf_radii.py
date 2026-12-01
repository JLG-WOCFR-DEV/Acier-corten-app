"""Measure sensitivity of the loaded neck-root peak to the as-cut radius hypothesis."""

import argparse
from pathlib import Path

from compare_leaf_joint import verified_field
from oxypanel import stress_convergence
from oxypanel.mechanical_case import read_json, write_json


def compare(reference, folders):
    cases = []
    paths = iter(folders)
    for radius in (0.75, 1.0, 1.25):
        meshes = []
        fields = []
        for level in (3, 4):
            row, full, local = verified_field(reference, next(paths), level, 48, radius)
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
        cases.append(dict(radius_mm=radius, meshes=meshes, mesh_checks=checks))
    nominal = cases[1]["meshes"][-1]["loaded"]["peak_MPa"]
    for row in cases:
        row["change_vs_R1_percent"] = 100 * (row["meshes"][-1]["loaded"]["peak_MPa"] / nominal - 1)
    return dict(
        radius_source="hypothetical",
        segments_per_quarter=48,
        source_run_sha256=reference["source_run_sha256"],
        solver_image_id=reference["solver_image_id"],
        cases=cases,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("folders", nargs=6, type=Path, help="Niveaux 3 et 4 pour chaque rayon croissant")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_json(args.output, compare(read_json(args.reference), args.folders))
