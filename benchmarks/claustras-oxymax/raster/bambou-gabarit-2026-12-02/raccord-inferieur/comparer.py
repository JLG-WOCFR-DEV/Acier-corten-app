"""Relance le protocole de référence avec le renfort local."""
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "simulation"))
from simuler import main  # noqa: E402

if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), source=here / "bambou-renforce.svg", output=here)
