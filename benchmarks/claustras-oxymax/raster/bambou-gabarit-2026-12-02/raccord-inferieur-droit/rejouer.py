"""Reconstruit le renfort du raccord inférieur droit puis calcule sa flexion sous poids propre."""
from argparse import ArgumentParser
from pathlib import Path
import sys

from shapely.geometry import box

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent / "raccord-inferieur"), str(here.parent / "simulation")]
from renforcer import reinforce  # noqa: E402
from simuler import main  # noqa: E402

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    source = here / "bambou-droit.svg"
    reinforce(here, here.parent / "raccord-gauche-troisieme/bambou-gauche.svg", source,
              box(310, 369, 335, 381), box(308, 363.5, 337, 381))
    main(args.work.resolve(), source, here)
