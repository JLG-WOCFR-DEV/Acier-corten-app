"""Reconstruit le cinquième renfort du raccord inférieur gauche puis calcule sa flexion sous poids propre."""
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
    source = here / "bambou-gauche.svg"
    reinforce(here, here.parent / "raccord-gauche-quatrieme/bambou-gauche.svg", source,
              box(39, 315, 69, 328), box(38, 310.08, 73, 330))
    main(args.work.resolve(), source, here)
