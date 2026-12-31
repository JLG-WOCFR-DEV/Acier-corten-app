"""Reconstruit le renfort du raccord supérieur droit puis calcule sa flexion sous poids propre."""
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
    source = here / "bambou-sup-droit.svg"
    reinforce(here, here.parent / "raccord-gauche-cinquieme/bambou-gauche.svg", source,
              None, box(372, 19, 383, 24))
    main(args.work.resolve(), source, here)
