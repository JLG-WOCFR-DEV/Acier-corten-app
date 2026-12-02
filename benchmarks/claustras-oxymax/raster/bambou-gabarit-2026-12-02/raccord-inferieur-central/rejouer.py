"""Reconstruit le renfort du raccord inférieur central puis calcule sa flexion sous poids propre."""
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
    source = here / "bambou-central.svg"
    reinforce(
        here,
        here.parent / "raccord-superieur-droit/bambou-sup-droit.svg",
        source,
        box(132, 356, 152, 370),
        box(133.8, 349.85, 152, 370),
        expected={"THIN_METAL": 7, "CANTILEVER": 1},
    )
    main(args.work.resolve(), source, here)
