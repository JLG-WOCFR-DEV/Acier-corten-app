import importlib.metadata
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageOps
import vtracer
from .model import InputError


def _vectorize(source, target, threshold=128, black_is_metal=True):
    if not 1 <= threshold <= 254:
        raise InputError("Le seuil doit être compris entre 1 et 254.")
    with Image.open(source) as raw:
        raw = ImageOps.exif_transpose(raw)
        rgba = raw.convert("RGBA")
        canvas = Image.new("RGBA",rgba.size,"white")
        canvas.alpha_composite(rgba)
        gray = canvas.convert("L")
        if not black_is_metal:
            gray = ImageOps.invert(gray)
        binary = gray.point(lambda x: 0 if x < threshold else 255,mode="1")
        normalized = target.with_suffix(".binary.png")
        binary.save(normalized)
        width,height = binary.size
    # vtracer 0.6.15 / CPython 3.14 macOS: keyword extraction crashes in PyO3.
    # Positional call verified with the raster regression fixture.
    vtracer.convert_image_to_svg_py(str(normalized),str(target),"binary","stacked",
        "polygon",0,6,16,60,4.0,10,45,5)
    return {"engine":"vtracer", "version":importlib.metadata.version("vtracer"),
        "threshold":threshold,"source_black_is_metal":black_is_metal,
        "width_px":width,"height_px":height,
        "note":"La précision physique de l'image source ne constitue pas une tolérance de fabrication."}


def vectorize(source,target,threshold=128,black_is_metal=True):
    try:
        result = subprocess.run([sys.executable,"-m","oxypanel.raster",str(source),str(target),
            str(threshold),"black" if black_is_metal else "white"],capture_output=True,text=True,timeout=90)
    except subprocess.TimeoutExpired as exc:
        raise InputError("Vectorisation interrompue après 90 s ; aucun résultat accepté.") from exc
    if result.returncode:
        raise InputError(f"Échec du processus VTracer ({result.returncode}) : {result.stderr[-1000:]}")
    return json.loads(result.stdout)


if __name__ == "__main__":
    print(json.dumps(_vectorize(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4]=="black")))
