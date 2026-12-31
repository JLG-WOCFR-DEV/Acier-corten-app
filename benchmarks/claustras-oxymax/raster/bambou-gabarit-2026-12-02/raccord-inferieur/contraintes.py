"""Compare le même voisinage du raccord sur les deux séries de calcul."""
import json
from pathlib import Path
from argparse import ArgumentParser

import numpy as np
from oxypanel.mechanical_case import read_json
from oxypanel.mechanical_study import verified_json
from oxypanel.view3d import mesh_payload


def local_peak(folder, bounds):
    run = verified_json(folder, "run.json")
    mesh, fields = [read_json(folder/run["artifacts"][k]) for k in ("mesh", "fields")]
    view = mesh_payload(mesh, fields, "calculix", 3)
    xy = np.array(view["positions_mm"])[np.array(view["triangles"])].mean(axis=1)
    x, y = xy[:, 0], 400-xy[:, 1]
    xmin, ymin, xmax, ymax = bounds
    region = (x >= xmin) & (x <= xmax) & (y >= ymin) & (y <= ymax)
    stress = np.asarray(view["stress"]["element_MPa"])
    i = np.flatnonzero(region)[stress[region].argmax()]
    return dict(pic_MPa=float(stress[i]), xy_mm=[x[i], y[i]])


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs=2)
    parser.add_argument("--bounds", nargs=4, type=float, default=(40, 355, 75, 382))
    args = parser.parse_args()
    print(json.dumps({h: [local_peak(root/h, args.bounds) for root in args.runs]
                      for h in ("3", "2", "1.5")}, indent=2))
