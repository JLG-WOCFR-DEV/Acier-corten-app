"""Comparer en pression normale les deux formats de bambou sur deux poteaux."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

from oxypanel.mechanical_case import write_json

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from banc import FORMATS, INITIAL_BOW_MM, calculate

PRESSURE_PA = 600
LEVELS = {"large": "maille-large", "grossier": "grossier"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pression", type=float, default=PRESSURE_PA, help="Pression normale en Pa")
    parser.add_argument("--epaisseur", type=float, choices=(3., 4., 5.), help="Épaisseur nominale en mm")
    parser.add_argument("--traverse", action="store_true", help="Ajouter un tube carré en acier 40 × 40 × 3 mm à mi-hauteur")
    parser.add_argument("--maille", choices=LEVELS, action="append", help="Par défaut, les deux maillages")
    args = parser.parse_args()
    source, output = args.source, args.output
    output.mkdir(exist_ok=False)

    def run(job):
        name, level = job
        previous = source / name / LEVELS[level]
        return calculate(previous, output / name / level, INITIAL_BOW_MM,
                         pressure_pa=args.pression, thickness_mm=args.epaisseur, with_traverse=args.traverse)

    jobs = [(name, level) for level in (args.maille or LEVELS) for name in FORMATS]
    results = {name: {} for name in FORMATS}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for (name, level), summary in zip(jobs, pool.map(run, jobs)):
            results[name][level] = summary
    write_json(output / "comparaison.json", results)


if __name__ == "__main__":
    main()
