"""Build the scanned material layers and HDR environments shown by the 3D view.

Sources are CC0 scans from ambientCG and Poly Haven, downloaded by hand into one folder
(see desktop/public/materials/SOURCES.md for the exact files). Each layer becomes three
files in desktop/public/materials:

- `<layer>-color.webp`: albedo, sRGB, 1024 px;
- `<layer>-normal.jpg`: OpenGL tangent normals, 1024 px, JPEG 4:4:4 so x and y keep
  full resolution;
- `<layer>-hrm.jpg`: height (R), roughness (G), metalness (B), linear, 512 px, 4:4:4.

The HDR environments are copied unchanged.

    .venv/bin/python scripts/build_material_textures.py SOURCE_FOLDER [LAYER ...]

Named layers alone are rebuilt; the others and the environments keep their files.
"""
import hashlib
import json
from pathlib import Path
import shutil
import sys

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "desktop/public/materials"
SIZE, DATA_SIZE = 1024, 512

# Layer → (source asset, files relative to the source folder). A missing metalness map is a
# dielectric (0).
LAYERS = {
    "millscale": ("ambientCG Metal046B", {
        "color": "Metal046B/Metal046B_1K-JPG_Color.jpg",
        "normal": "Metal046B/Metal046B_1K-JPG_NormalGL.jpg",
        "height": "Metal046B/Metal046B_1K-JPG_Displacement.jpg",
        "roughness": "Metal046B/Metal046B_1K-JPG_Roughness.jpg",
        "metalness": "Metal046B/Metal046B_1K-JPG_Metalness.jpg",
    }),
    "flashrust": ("ambientCG Rust007", {
        "color": "Rust007/Rust007_1K-JPG_Color.jpg",
        "normal": "Rust007/Rust007_1K-JPG_NormalGL.jpg",
        "height": "Rust007/Rust007_1K-JPG_Displacement.jpg",
        "roughness": "Rust007/Rust007_1K-JPG_Roughness.jpg",
    }),
    "rust": ("ambientCG Rust009", {
        "color": "Rust009/Rust009_1K-JPG_Color.jpg",
        "normal": "Rust009/Rust009_1K-JPG_NormalGL.jpg",
        "height": "Rust009/Rust009_1K-JPG_Displacement.jpg",
        "roughness": "Rust009/Rust009_1K-JPG_Roughness.jpg",
    }),
    "patina": ("ambientCG Rust004", {
        "color": "Rust004/Rust004_1K-JPG_Color.jpg",
        "normal": "Rust004/Rust004_1K-JPG_NormalGL.jpg",
        "height": "Rust004/Rust004_1K-JPG_Displacement.jpg",
        "roughness": "Rust004/Rust004_1K-JPG_Roughness.jpg",
        "metalness": "Rust004/Rust004_1K-JPG_Metalness.jpg",
    }),
    "brushed": ("ambientCG Metal009", {
        "color": "Metal009/Metal009_1K-JPG_Color.jpg",
        "normal": "Metal009/Metal009_1K-JPG_NormalGL.jpg",
        "height": "Metal009/Metal009_1K-JPG_Displacement.jpg",
        "roughness": "Metal009/Metal009_1K-JPG_Roughness.jpg",
        "metalness": "Metal009/Metal009_1K-JPG_Metalness.jpg",
    }),
}
HDRI = {"studio": "hdri/monochrome_studio_03_1k.hdr", "overcast": "hdri/farmland_overcast_1k.hdr"}


def square(path, mode, size):
    image = Image.open(path)
    if image.size[0] != image.size[1]:
        raise SystemExit(f"{path}: carte non carrée {image.size}")
    return ImageOps.exif_transpose(image).convert(mode).resize((size, size), Image.Resampling.LANCZOS)


def channel(source, files, name):
    if name in files:
        return square(source / files[name], "L", DATA_SIZE)
    return Image.new("L", (DATA_SIZE, DATA_SIZE), 0)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(source, only=()):
    TARGET.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((TARGET / "manifest.json").read_text()) if only else {"layers": {}, "hdri": {}}
    for layer, (asset, files) in LAYERS.items():
        if only and layer not in only:
            continue
        outputs = {
            "color": TARGET / f"{layer}-color.webp",
            "normal": TARGET / f"{layer}-normal.jpg",
            "hrm": TARGET / f"{layer}-hrm.jpg",
        }
        square(source / files["color"], "RGB", SIZE).save(outputs["color"], quality=86, method=6)
        square(source / files["normal"], "RGB", SIZE).save(outputs["normal"], quality=90, subsampling=0)
        hrm = Image.merge("RGB", [channel(source, files, name) for name in ("height", "roughness", "metalness")])
        hrm.save(outputs["hrm"], quality=92, subsampling=0)
        manifest["layers"][layer] = {
            "asset": asset,
            "sources": {key: digest(source / path) for key, path in files.items()},
            "outputs": {key: {"file": path.name, "sha256": digest(path)} for key, path in outputs.items()},
        }
    for name, path in () if only else HDRI.items():
        output = TARGET / f"{name}.hdr"
        shutil.copyfile(source / path, output)
        manifest["hdri"][name] = {"source": Path(path).name, "sha256": digest(output)}
    (TARGET / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
    total = sum(path.stat().st_size for path in TARGET.iterdir() if path.is_file())
    print(f"{TARGET.relative_to(ROOT)} : {total / 1e6:.1f} Mo")


if __name__ == "__main__":
    if len(sys.argv) < 2 or set(sys.argv[2:]) - set(LAYERS):
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]).resolve(), sys.argv[2:])
