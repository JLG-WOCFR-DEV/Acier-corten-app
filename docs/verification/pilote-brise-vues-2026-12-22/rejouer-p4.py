"""Rejoue P4 : panneaux dont le métal s’arrête avant l’appui, mesurés tels quels puis bord refermé.

PYTHONPATH=src python rejouer-p4.py <dossier des images nommées par SHA-256>
Lecture : première proposition de l’application, sur les panneaux redressés du pilote. Écrit apres-p4.json à côté.
"""

import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from rejouer import straighten
from shapely import wkt
from shapely.geometry import box

from oxypanel import cli, image_reading
from oxypanel.flatness import flatness
from oxypanel.model import Settings

FRAMING = {"schema_version": 1, "source_sha256": "0" * 64, "options": {"mode": "crop"}}


def ratio(geometry, settings):
    value = flatness(geometry, settings)[0]["supports"]["vertical_edges"]["yield_ratio"]
    return value and round(value, 2)


def replay(panel, images):
    width, height = panel["largeur_mm"], panel["hauteur_mm"]
    settings = Settings(panel_width_mm=width, panel_height_mm=height)
    flat = straighten(images / panel["image_sha256"], panel["coins_pourcent"], width, height)
    best = image_reading.candidates(flat)[0]
    options = {key: best[key] for key in ("reading", "threshold", "invert")}
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        flat.save(folder / "image.png")
        report = cli.process(folder / "image.png", folder / "sortie", settings, threshold=options["threshold"],
                             invert=options["invert"], raster_options=options, import_framing=FRAMING)
        geometry = wkt.loads((folder / "sortie/panel-01.wkt").read_text())
    analysis = report["panels"][0]
    codes = {finding["code"] for finding in analysis["findings"]} & {"EDGE_GAP", "NO_LOAD_PATH", "WIND_YIELD"}
    if not codes - {"WIND_YIELD"}:
        return None
    left, _, right, _ = geometry.bounds
    closed = geometry.union(box(0, 0, left + 0.01, height)).union(box(right - 0.01, 0, width, height))
    return {
        "id": panel["id"],
        "dessin": panel["dessin"],
        "vide_au_bord_mm": [round(left, 1), round(width - right, 1)],
        "part_de_la_limite_elastique": ratio(geometry, settings),
        "bord_referme": ratio(closed, settings),
        "constats": sorted(codes),
        "criteres": {row["label"]: row["status"] for row in analysis["verdict"]["criteria"][:2]},
    }


def main():
    here = Path(__file__).parent
    panels = json.loads((here / "pilote.json").read_text(encoding="utf-8"))["panneaux"]
    with ProcessPoolExecutor(6) as pool:
        rows = [row for row in pool.map(replay, panels, [Path(sys.argv[1])] * len(panels)) if row]
    (here / "apres-p4.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
