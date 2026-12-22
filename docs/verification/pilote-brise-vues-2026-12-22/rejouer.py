"""Rejoue le pilote sur des images gardées hors du dépôt : même parcours d'import et d'analyse que l'application.

PYTHONPATH=src python rejouer.py <dossier des images nommées par SHA-256> [id,id…] [--bord]
Passages : image du vendeur telle quelle, recadrée au seuil 128, au seuil réglé, puis préparée hors de l’application
(agrandie, lissée, sans pixel isolé). Depuis la correction de l’import, l’application nettoie elle-même le masque refusé.
--bord : remet du métal sur trois pixels au bord, pour isoler les faux blocages dus au recadrage.
"""

import collections
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from oxypanel import cli
from oxypanel.model import Settings


def otsu(gray):
    count = np.bincount(gray.ravel(), minlength=256).astype(float)
    weight, mean = count.cumsum(), (count * np.arange(256)).cumsum()
    with np.errstate(all="ignore"):
        spread = (mean[-1] * weight - mean * weight[-1]) ** 2 / (weight * (weight[-1] - weight))
    return int(np.nanargmax(spread[1:254])) + 2


def straighten(source, corners, width, height):
    """Panneau vu de face, sur fond blanc, à partir de ses quatre coins en pourcentage de l’image."""
    picture = Image.open(source).convert("RGBA")
    white = Image.new("RGBA", picture.size, "white")
    white.alpha_composite(picture)
    points = [(x * picture.width / 100, y * picture.height / 100) for x, y in corners]
    side = [math.dist(points[i], points[(i + 1) % 4]) for i in range(4)]
    columns = round(max(side[0], side[2], max(side[1], side[3]) * width / height))
    rows = round(columns * height / width)
    system, target = [], []
    for (u, v), (x, y) in zip([(0, 0), (columns, 0), (columns, rows), (0, rows)], points):
        system += [[u, v, 1, 0, 0, 0, -u * x, -v * x], [0, 0, 0, u, v, 1, -u * y, -v * y]]
        target += [x, y]
    matrix = np.linalg.solve(np.array(system, float), np.array(target)).tolist()
    return white.convert("RGB").transform((columns, rows), Image.PERSPECTIVE, matrix, Image.BICUBIC)


def prepare(picture, mm_per_pixel, threshold, invert, border):
    """Correction à l’essai : agrandir, lisser, seuiller, ôter les poussières (7 mm²) et les contacts par un coin."""
    gray = np.array(picture.convert("L")).astype("float32")
    zoom = min(max(1, min(4, math.ceil(mm_per_pixel))), int(3000 / max(gray.shape)) or 1)
    if zoom > 1:
        enlarged = Image.fromarray(gray).resize((gray.shape[1] * zoom, gray.shape[0] * zoom), Image.BICUBIC)
        gray = np.array(enlarged)
    metal = (ndimage.gaussian_filter(gray, 0.8) < threshold) != invert
    smallest = max(6, 7 / (mm_per_pixel / zoom) ** 2)
    for value in (True, False):
        labels, _ = ndimage.label(metal == value, np.ones((3, 3)) if value else None)
        small = np.bincount(labels.ravel()) < smallest
        small[0] = False
        metal[small[labels]] = not value
    for _ in range(50):
        a, b, c, d = metal[:-1, :-1], metal[:-1, 1:], metal[1:, :-1], metal[1:, 1:]
        y, x = np.nonzero((a & d & ~b & ~c) | (b & c & ~a & ~d))
        if not len(y):
            break
        metal[y, x] = metal[y, x + 1] = metal[y + 1, x] = metal[y + 1, x + 1] = True
    if border:
        metal[:3] = metal[-3:] = metal[:, :3] = metal[:, -3:] = True
    return Image.fromarray(np.where(metal, 0, 255).astype("uint8"))


def analyse(picture, panel, folder, threshold, invert, dust=0):
    if isinstance(picture, Path):
        source = picture
    else:
        source = Path(folder) / "image.png"
        picture.save(source)
    settings = Settings(panel_width_mm=panel["largeur_mm"], panel_height_mm=panel["hauteur_mm"])
    framing = {"schema_version": 1, "source_sha256": "0" * 64, "options": {"mode": "crop"}}
    raster = {"threshold": threshold, "invert": invert, "dust_area_mm2": dust}
    try:
        report = cli.process(source, Path(folder) / "sortie", settings, threshold=threshold, invert=invert,
                             import_framing=framing, raster_options=raster)
    except Exception as error:  # Une erreur imprévue de l’application est un résultat du pilote.
        return f"refus : {error}"
    codes = collections.Counter(finding["code"] for finding in report["panels"][0]["findings"])
    flat = report["panels"][0]["metrics"]["flatness"]
    # None : une colonne sans métal au bord, donc aucun chemin d’effort jusqu’au poteau.
    ratio = flat["supports"][flat["governing_support"]]["yield_ratio"]
    repair = report["raster"].get("mask_repair")
    codes["grille_nettoyage"] = repair["scale"] if repair else 0
    return report["verdict"]["status"], {"ratio_vent": ratio and round(ratio, 2), **codes}


def main():
    arguments = [value for value in sys.argv[1:] if value != "--bord"]
    folder, wanted = Path(arguments[0]), arguments[1].split(",") if len(arguments) > 1 else None
    data = json.loads(Path(__file__).with_name("pilote.json").read_text(encoding="utf-8"))
    for panel in data["panneaux"]:
        if wanted and panel["id"] not in wanted:
            continue
        flat = straighten(folder / panel["image_sha256"], panel["coins_pourcent"], panel["largeur_mm"], panel["hauteur_mm"])
        threshold = panel["reglage"].get("seuil") or otsu(np.array(flat.convert("L")))
        invert = panel["reglage"].get("inv", False)
        clean = prepare(flat, panel["mm_par_pixel"], threshold, invert, "--bord" in sys.argv)
        # L’application seuille l’image inversée : le seuil réglé sur l’image d’origine devient 256 - seuil.
        level_read = 256 - threshold if invert else threshold
        vendor = folder / panel["image_sha256"]
        for name, picture, level, flipped, dust in (
            ("telle quelle", vendor, 128, False, 0),
            ("seuil 128", flat, 128, False, 0),
            (f"seuil {threshold}", flat, level_read, invert, 0),
            ("préparée", clean, 128, False, 0),
            ("préparée, poussières 100 mm²", clean, 128, False, 100),
        ):
            with tempfile.TemporaryDirectory() as temporary:
                if picture is vendor:
                    with Image.open(vendor) as image:
                        picture = Path(temporary) / f"vendeur.{image.format.lower().replace('jpeg', 'jpg')}"
                    shutil.copyfile(vendor, picture)
                print(panel["id"], name, analyse(picture, panel, temporary, level, flipped, dust), sep=" · ", flush=True)


if __name__ == "__main__":
    main()
