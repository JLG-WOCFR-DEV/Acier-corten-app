"""Measure sensitivity of the loaded neck-root peak to the as-cut width hypothesis."""

import argparse
from pathlib import Path

from compare_leaf_joint import compare_sensitivity
from oxypanel.mechanical_case import read_json, write_json

NECK_WIDTHS = (1.75, 2.0, 2.25)


def compare(reference, folders):
    cases = compare_sensitivity(reference, folders, ((1.0, width) for width in NECK_WIDTHS))
    nominal_peak = cases[1]["meshes"][-1]["loaded"]["peak_MPa"]
    for width, case in zip(NECK_WIDTHS, cases, strict=True):
        peak = case["meshes"][-1]["loaded"]["peak_MPa"]
        case.update(neck_width_mm=width, change_vs_nominal_percent=100 * (peak / nominal_peak - 1))
    return dict(
        width_source="hypothetical",
        fillet_radius_mm=1.0,
        segments_per_quarter=48,
        source_run_sha256=reference["source_run_sha256"],
        solver_image_id=reference["solver_image_id"],
        cases=cases,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("folders", nargs=6, type=Path, help="Niveaux 3 et 4 pour chaque largeur croissante")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_json(args.output, compare(read_json(args.reference), args.folders))
