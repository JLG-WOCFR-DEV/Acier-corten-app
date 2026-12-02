"""Compare le même voisinage du raccord sur les deux séries de calcul."""
import json
from pathlib import Path
import sys

import numpy as np
from oxypanel.mechanical_case import read_json
from oxypanel.mechanical_study import verified_json
from oxypanel.view3d import mesh_payload


def local_peak(folder):
    run = verified_json(folder, "run.json")
    mesh, fields = [read_json(folder/run["artifacts"][k]) for k in ("mesh", "fields")]
    view = mesh_payload(mesh, fields, "calculix", 3)
    xy = np.array(view["positions_mm"])[np.array(view["triangles"])].mean(axis=1)
    x, y = xy[:, 0], 400-xy[:, 1]
    region = (x >= 40) & (x <= 75) & (y >= 355) & (y <= 382)
    stress = np.asarray(view["stress"]["element_MPa"])
    i = np.flatnonzero(region)[stress[region].argmax()]
    return dict(pic_MPa=float(stress[i]), xy_mm=[x[i], y[i]])


if __name__ == "__main__":
    print(json.dumps({h: [local_peak(Path(root)/h) for root in sys.argv[1:]]
                      for h in ("3", "2", "1.5")}, indent=2))
