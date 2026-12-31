"""Measure the interaction of neck width and fillet radius on the loaded root peak."""

import argparse
from itertools import product
from pathlib import Path

from compare_leaf_joint import compare_sensitivity
from compare_leaf_widths import NECK_WIDTHS
from oxypanel.mechanical_case import read_json, write_json

RADII = (0.75, 1.0, 1.25)
NOMINAL_WIDTH = 2.0
NOMINAL_RADIUS = 1.0


def additive_peak(peaks, width, radius):
    nominal = peaks[NOMINAL_WIDTH, NOMINAL_RADIUS]
    return peaks[width, NOMINAL_RADIUS] + peaks[NOMINAL_WIDTH, radius] - nominal


def compare(reference, folders):
    grid = tuple(product(NECK_WIDTHS, RADII))
    cases = compare_sensitivity(reference, folders, ((radius, width) for width, radius in grid))
    for index in (0, 1):
        peaks = {
            variant: case["meshes"][index]["loaded"]["peak_MPa"] for variant, case in zip(grid, cases, strict=True)
        }
        nominal = peaks[NOMINAL_WIDTH, NOMINAL_RADIUS]
        for (width, radius), case in zip(grid, cases, strict=True):
            peak = peaks[width, radius]
            additive = additive_peak(peaks, width, radius)
            mesh = case["meshes"][index]
            mesh.update(
                change_vs_nominal_percent=100 * (peak / nominal - 1),
                additive_peak_MPa=additive,
                interaction_MPa=peak - additive,
            )
    return dict(
        geometry_source="hypothetical",
        nominal_neck_width_mm=NOMINAL_WIDTH,
        nominal_fillet_radius_mm=NOMINAL_RADIUS,
        segments_per_quarter=48,
        source_run_sha256=reference["source_run_sha256"],
        solver_image_id=reference["solver_image_id"],
        cases=[
            dict(neck_width_mm=width, fillet_radius_mm=radius, **case)
            for (width, radius), case in zip(grid, cases, strict=True)
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument(
        "folders", nargs=18, type=Path, help="Niveaux 3 et 4 pour chaque couple (largeur, rayon), en ordre croissant"
    )
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_json(args.output, compare(read_json(args.reference), args.folders))
