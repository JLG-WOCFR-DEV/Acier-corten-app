"""Rejoue les 60 panneaux redressés du pilote : seuil par défaut, puis première lecture proposée par l’application.

PYTHONPATH=src python rejouer.py <dossier des images nommées par SHA-256> <dossier de sortie>
Écrit resultats.json et le masque tracé de chaque panneau. Les images des vendeurs restent hors du dépôt.
"""

import collections
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

from oxypanel import cli, image_reading
from oxypanel.model import Settings

PILOT = Path(__file__).parent.parent / "pilote-brise-vues-2026-12-22"
sys.path.insert(0, str(PILOT))
from rejouer import straighten  # noqa: E402

FRAMING = {"schema_version": 1, "source_sha256": "0" * 64, "options": {"mode": "crop"}}


def replay(panel, images, output):
    size = panel["largeur_mm"], panel["hauteur_mm"]
    flat = straighten(images / panel["image_sha256"], panel["coins_pourcent"], *size)
    best = image_reading.candidates(flat)[0]
    readings = {
        "seuil_128": {"threshold": 128, "invert": False},
        "proposee": {key: best[key] for key in ("reading", "threshold", "invert")},
    }
    row = {"id": panel["id"], "dessin_du_pilote": panel["dessin"], "prise_de_vue": panel["prise_de_vue"]}
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        flat.save(folder / "image.png")
        for name, options in readings.items():
            report = cli.process(
                folder / "image.png", folder / name, Settings(panel_width_mm=size[0], panel_height_mm=size[1]),
                threshold=options["threshold"], invert=options["invert"], raster_options=options,
                import_framing=FRAMING,
            )
            codes = collections.Counter(finding["code"] for finding in report["panels"][0]["findings"])
            doubt = report["raster"].get("reading_doubt")
            row[name] = {**options, "verdict": report["verdict"]["status"],
                         "lecture_incertaine": doubt and doubt["reasons"], "metal_separe": codes["DISCONNECTED_METAL"]}
        with Image.open(folder / "proposee/traced.binary.png") as mask:
            mask.convert("L").save(output / f"{panel['id']}.png")
    return row


def main():
    images, output = Path(sys.argv[1]), Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=True)
    panels = json.loads((PILOT / "pilote.json").read_text(encoding="utf-8"))["panneaux"]
    with ProcessPoolExecutor(6) as pool:
        rows = list(pool.map(replay, panels, [images] * len(panels), [output] * len(panels)))
    (output / "resultats.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
