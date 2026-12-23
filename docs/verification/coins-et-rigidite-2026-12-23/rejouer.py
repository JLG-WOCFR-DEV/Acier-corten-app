"""Effet du placement des coins sur la contrainte au vent, par les vraies opérations, puis contrôle au hasard.

PYTHONPATH=src python rejouer.py <dossier des images nommées par SHA-256> <dossier de sortie>
Écrit resultats.json. Les images des vendeurs restent hors du dépôt.
"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

from oxypanel import corner_placement, projects
from oxypanel.desktop_worker import dispatch
from oxypanel.model import Settings

NOTES = Path(__file__).parent.parent
PANELS = json.loads((NOTES / "pilote-brise-vues-2026-12-22/pilote.json").read_text(encoding="utf-8"))["panneaux"]
READINGS = {
    row["id"]: row["lecture"]
    for row in json.loads((NOTES / "photos-de-biais-2026-12-23/resultats.json").read_text(encoding="utf-8"))
}
DRAWS = 32
YIELD_MPA = 355


def call(operation, **fields):
    with contextlib.redirect_stdout(io.StringIO()):
        return dispatch({"operation": operation, **fields})


def percent(value):
    return None if value is None else round(100 * value)


def replay(panel, images, base, generator):
    vendor = images / panel["image_sha256"]
    with Image.open(vendor) as image:
        source = base / f"{panel['id']}.{image.format.lower().replace('jpeg', 'jpg')}"
    shutil.copyfile(vendor, source)
    root = base / panel["id"]
    size = {"panel_width_mm": panel["largeur_mm"], "panel_height_mm": panel["hauteur_mm"]}
    corners = [[x / 100, y / 100] for x, y in panel["coins_pourcent"]]
    project = call("new_project", path=str(root), source=str(source), settings=size)["project"]
    project = call(
        "straighten_photo",
        path=str(root),
        expected_updated_utc=project["updated_utc"],
        expected_source_sha256=project["source"]["sha256"],
        corners=corners,
        dimensions={**size, "panels": 1, "gap_mm": 0},
    )["project"]
    raster = {**project["raster"], **READINGS.get(panel["id"], {})}
    call("configure", path=str(root), settings=project["settings"], mechanical=project["mechanical"], raster=raster)
    started = time.perf_counter()
    analysed = call("analyze", path=str(root))["panels"][0]
    elapsed = time.perf_counter() - started
    flat = analysed["metrics"]["flatness"]
    line = next(item for item in analysed["verdict"]["criteria"] if item["criterion"] == "stiffness")
    # Independent check: corners drawn at random within the same step, not the sixteen moves of the engine.
    project = projects.load(root)[1]
    settings = Settings(**project["settings"])
    drawn = np.clip(np.array(corners) + generator.uniform(-1, 1, (DRAWS, 4, 2)) * corner_placement.STEP, 0, 1)
    request = {
        "photo": str(root / project["source_versions"][0]["path"]),
        "settings": project["settings"],
        "framing": project["import_framing"],
        "raster": raster,
        "site": None,
        "E_MPa": None,
        "ratio": settings.width_mm / settings.panel_height_mm,
    }
    stresses = [
        item[0] for item in corner_placement._run([{**request, "corners": drawn[i::8].tolist()} for i in range(8)])
    ]
    carried = [value / YIELD_MPA for value in stresses if value is not None]
    placed = flat["corner_placement"]
    return {
        "id": panel["id"],
        "largeur_photo_px": panel["pixels"][0],
        "contrainte_pourcent": percent(flat["supports"]["vertical_edges"]["yield_ratio"]),
        "etendue_pourcent": placed["yield_ratio"] and [percent(value) for value in placed["yield_ratio"]],
        "placements_sans_metal_continu": placed["unsupported"],
        "tirages": len(stresses),
        "tirages_etendue_pourcent": [percent(min(carried)), percent(max(carried))] if carried else None,
        "tirages_sans_metal_continu": len(stresses) - len(carried),
        "rigidite": line["status"],
        "constats": line["codes"],
        "analyse_s": round(elapsed, 1),
    }


def main():
    images, output = Path(sys.argv[1]), Path(sys.argv[2])
    generator = np.random.default_rng(20261223)
    rows = []
    with tempfile.TemporaryDirectory() as temporary:
        os.environ["XDG_DATA_HOME"] = temporary
        for panel in PANELS:
            if panel["id"] == "5118f" or "biais" in panel["prise_de_vue"]:
                rows.append(replay(panel, images, Path(temporary), generator))
                print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    (output / "resultats.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
