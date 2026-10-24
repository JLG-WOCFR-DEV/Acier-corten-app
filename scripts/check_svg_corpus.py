"""Check SVG baselines read-only; --update explicitly rewrites accepted WKT files.

Run from the repository: .venv/bin/python scripts/check_svg_corpus.py [--update]
Area differences and symmetric differences are printed before any update.
"""

import argparse
import json
from pathlib import Path

from shapely import from_wkt, to_wkt

from oxypanel.model import InputError
from oxypanel.svg import read_svg

CORPUS = Path(__file__).resolve().parents[1] / "tests/corpus/svg"


def check(corpus=CORPUS, *, update=False):
    passed = True
    for case in json.loads((corpus / "cases.json").read_text()):
        source = corpus / case["file"]
        try:
            actual = read_svg(source, case["width_mm"], case["height_mm"])
        except InputError as error:
            matches = case.get("refusal", "\0") in str(error) and error.code == case.get("code")
            print(f"{source.name}: {'expected refusal' if matches else 'UNEXPECTED REFUSAL'}: {error}")
            passed &= matches
            continue
        if "refusal" in case:
            print(f"{source.name}: UNEXPECTED ACCEPTANCE")
            passed = False
            continue
        target = source.with_suffix(".wkt")
        expected = from_wkt(target.read_text())
        delta = actual.area - expected.area
        difference = actual.symmetric_difference(expected).area
        print(f"{source.name}: area delta {delta:+.9f} mm²; symmetric difference {difference:.9f} mm²")
        if update:
            target.write_text(to_wkt(actual.normalize(), rounding_precision=9) + "\n")
        elif difference > 1e-7 or actual.boundary.hausdorff_distance(expected.boundary) > 1e-7:
            passed = False
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="Explicitly regenerate accepted WKT baselines")
    args = parser.parse_args()
    raise SystemExit(0 if check(update=args.update) else 1)
