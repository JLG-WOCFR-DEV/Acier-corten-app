"""Measure sensitivity of the loaded neck-root peak to the as-cut radius hypothesis."""

import argparse
from pathlib import Path

from compare_leaf_joint import compare_sensitivity
from oxypanel.mechanical_case import read_json, write_json


def compare(reference, folders):
    radii = (0.75, 1.0, 1.25)
    cases = compare_sensitivity(reference, folders, ((radius, 2.0) for radius in radii))
    cases = [dict(radius_mm=radius, **case) for radius, case in zip(radii, cases, strict=True)]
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
