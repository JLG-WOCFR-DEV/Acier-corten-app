"""Prepare a slender strip convergence study; no production panel approval."""
import argparse
from pathlib import Path
import subprocess
import sys
from shapely.geometry import box
from oxypanel.solvers import write_decks


def prepare(root):
    root = Path(root)
    if root.exists() and any(root.iterdir()):
        raise ValueError("Use a new empty output directory.")
    for size in (15, 7.5, 3.75):
        folder = root / f"beam-{size:g}"
        folder.mkdir(parents=True)
        source = folder / "source.wkt"
        source.write_text(box(0, 0, 30, 300).wkt)
        subprocess.run([sys.executable, "-m", "oxypanel.mesh_worker", str(source),
                        str(folder / "mesh"), "--size", str(size), "--height", "300"],
                       check=True, timeout=120)
        write_decks(folder / "mesh/mesh.json", folder / "solver", 3., 1e-5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    prepare(parser.parse_args().out)
