"""Reconstruit le pied central puis calcule sa flexion sous poids propre."""
from pathlib import Path
import sys
from shapely.geometry import box

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent / "raccord-inferieur"), str(here.parent / "simulation")]
from renforcer import reinforce  # noqa: E402
from simuler import main  # noqa: E402

if __name__ == "__main__":
    source = here / "bambou-central.svg"
    reinforce(here, here.parent / "raccord-inferieur/bambou-renforce.svg", source,
              box(134, 368, 161, 381), box(132, 354, 164, 381))
    main(Path(sys.argv[1]).resolve(), source, here)
