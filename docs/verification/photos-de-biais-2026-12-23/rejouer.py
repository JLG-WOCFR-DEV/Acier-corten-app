"""Rejoue les photos de biais du pilote par les vraies opérations : import, redressement, lecture proposée, analyse.

PYTHONPATH=src python rejouer.py <dossier des images nommées par SHA-256> <dossier de sortie>
Écrit resultats.json et, pour l’œil, la photo redressée et le métal lu. Les images des vendeurs restent hors du dépôt.
"""

import collections
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from oxypanel.desktop_worker import dispatch

PILOT = Path(__file__).parent.parent / "pilote-brise-vues-2026-12-22"
sys.path.insert(0, str(PILOT))
from rejouer import straighten  # noqa: E402


def call(operation, **fields):
    with contextlib.redirect_stdout(io.StringIO()):
        return dispatch({"operation": operation, **fields})


def leaning(corners, width, height):
    """Écart restant, en mm, entre les coins et le meilleur cadre droit : ce que « Recadrer » seul ne corrige pas."""
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = corners
    left, right, top, bottom = (ax + dx) / 2, (bx + cx) / 2, (ay + by) / 2, (cy + dy) / 2
    across = max(abs(ax - dx), abs(bx - cx)) / 2 * width / (right - left)
    along = max(abs(ay - by), abs(cy - dy)) / 2 * height / (bottom - top)
    return round(max(across, along))


def replay(panel, images, output, base):
    width, height = panel["largeur_mm"], panel["hauteur_mm"]
    vendor = images / panel["image_sha256"]
    with Image.open(vendor) as image:
        source = base / f"{panel['id']}.{image.format.lower().replace('jpeg', 'jpg')}"
    shutil.copyfile(vendor, source)
    root = base / panel["id"]
    current = call("new_project", path=str(root), source=str(source), settings={"panel_width_mm": width, "panel_height_mm": height})
    project = current["project"]
    current = call(
        "straighten_photo",
        path=str(root),
        expected_updated_utc=project["updated_utc"],
        expected_source_sha256=project["source"]["sha256"],
        corners=[[x / 100, y / 100] for x, y in panel["coins_pourcent"]],
        dimensions={"panel_width_mm": width, "panel_height_mm": height, "panels": 1, "gap_mm": 0},
    )
    project = current["project"]
    record = project["source"]["straightening"]
    with Image.open(root / project["source"]["path"]) as flat:
        flat.load()
    reference = straighten(vendor, panel["coins_pourcent"], width, height).resize(flat.size)
    difference = np.abs(np.asarray(flat, float) - np.asarray(reference, float)).mean()
    best = call(
        "suggest_readings",
        path=str(root),
        expected_source_sha256=project["source"]["sha256"],
        settings=project["settings"],
    )["readings"][0]
    raster = {**project["raster"], **{key: best[key] for key in ("reading", "threshold", "invert")}}
    call("configure", path=str(root), settings=project["settings"], mechanical=project["mechanical"], raster=raster)
    analysed = call("analyze", path=str(root))
    panel_report = analysed["panels"][0]
    codes = collections.Counter(finding["code"] for finding in panel_report["findings"])
    flat.save(output / f"{panel['id']}-redressee.png")
    (output / f"{panel['id']}.svg").write_text(panel_report["preview_svg"], encoding="utf-8")
    return {
        "id": panel["id"],
        "prise_de_vue": panel["prise_de_vue"],
        "ecart_sans_redressement_mm": leaning(panel["coins_pourcent"], width, height),
        "taille_px": record["size_px"],
        "mm_par_pixel": round(width / record["size_px"][0], 2),
        "mm_par_pixel_au_plus_loin": round(width / record["size_px"][0] / record["density"], 2),
        "ecart_moyen_avec_la_preparation_du_pilote_niveaux": round(float(difference), 2),
        "lecture": {key: raster[key] for key in ("reading", "threshold", "invert")},
        "verdict": panel_report["verdict"]["status"],
        "criteres_bloquants": [item["label"] for item in panel_report["verdict"]["criteria"] if item["status"] == "blocked"],
        "lecture_incertaine": codes["IMAGE_READING"],
        "metal_separe": codes["DISCONNECTED_METAL"],
    }


def main():
    images, output = Path(sys.argv[1]), Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=True)
    panels = json.loads((PILOT / "pilote.json").read_text(encoding="utf-8"))["panneaux"]
    rows = []
    with tempfile.TemporaryDirectory() as temporary:
        os.environ["XDG_DATA_HOME"] = temporary
        for panel in panels:
            if "biais" in panel["prise_de_vue"]:
                rows.append(replay(panel, images, output, Path(temporary)))
                print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    (output / "resultats.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
