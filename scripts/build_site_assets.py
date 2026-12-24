"""Build the photographed places, the people and the concrete plinth shown around the panel.

    .venv/bin/python scripts/build_site_assets.py PLACES_FOLDER FIGURES_FOLDER

PLACES_FOLDER holds the 8K panoramas named in PLACES and the concrete named in CONCRETE; FIGURES_FOLDER is the one given to
scripts/pose_site_figures.py, after it ran. Sources are listed in desktop/public/materials/SOURCES.md.

A place becomes two files in desktop/public/materials, which agree with each other:

- `place-<id>.webp`: the panorama as the renderer would show it (exposure and neutral tone mapping of three.js);
- `place-<id>.hdr`: what lights the panel, in the same units, without its sun. The sun's direction and energy are
  printed for desktop/src/view3d/places.ts, where it becomes a light that casts shadows.

A figure becomes `figure-<id>.bin` (see `pack`), `figure-<id>-color.webp` and `figure-<id>-normal.jpg`.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "desktop/public/materials"
# Place → panorama, exposure, whether its sun is visible.
PLACES = {
    "garden": ("suburban_garden_8k.hdr", 2.1, True),
    "terrace": ("lythwood_terrace_8k.hdr", 2.0, False),
    "courtyard": ("quadrangle_sunny_8k.hdr", 2.4, True),
}
# 8K maps of a 3 200 mm square; the plinth shows an unmarked 600 mm of them, mirrored from one repeat to the next.
CONCRETE = {"color": "plastered_wall_04/plastered_wall_04_diff_8k.jpg",
            "normal": "plastered_wall_04/plastered_wall_04_nor_gl_8k.jpg"}
CONCRETE_CROP = (6400, 768, 7936, 2304)
LUMINANCE = np.array([0.2126, 0.7152, 0.0722], np.float32)
# Atlas cells (x, y, size) of a 2048 × 1024 colour sheet; the normal sheet is half as large.
CELLS = {"body": (0, 0, 1024), "head": (1024, 0, 512), "opacity": (1024, 512, 512),
         "chair": (1536, 0, 512), "table": (1536, 512, 512)}


def read_hdr(path):
    """Radiance RGBE, new run-length encoding only: linear RGB, top row first."""
    raw = path.read_bytes()
    head, size, body = raw.partition(b"\n\n")[0], None, raw.partition(b"\n\n")[2]
    if b"32-bit_rle_rgbe" not in head:
        raise SystemExit(f"{path}: format inattendu")
    size, _, body = body.partition(b"\n")
    _, height, _, width = size.split()
    height, width = int(height), int(width)
    data = np.frombuffer(body, np.uint8)
    out, at = np.empty((height, 4, width), np.uint8), 0
    for row in range(height):
        if tuple(data[at:at + 2]) != (2, 2):
            raise SystemExit(f"{path}: ligne non compressée")
        at += 4
        for channel in range(4):
            line, x = out[row, channel], 0
            while x < width:
                run = int(data[at])
                if run > 128:
                    line[x:x + run - 128] = data[at + 1]
                    x, at = x + run - 128, at + 2
                else:
                    line[x:x + run] = data[at + 1:at + 1 + run]
                    x, at = x + run, at + 1 + run
    exponent = out[:, 3].astype(np.int32)
    scale = np.where(exponent, np.ldexp(1.0, exponent - 136), 0).astype(np.float32)
    return out[:, :3].transpose(0, 2, 1) * scale[..., None]


def write_hdr(path, image):
    """Flat RGBE: read by three's HDRLoader."""
    top = image.max(-1)
    mantissa, exponent = np.frexp(top)
    scale = np.where(top > 1e-32, mantissa * 256 / np.maximum(top, 1e-32), 0)
    pixels = np.empty((*image.shape[:2], 4), np.uint8)
    pixels[..., :3] = np.clip(image * scale[..., None], 0, 255)
    pixels[..., 3] = np.where(top > 1e-32, exponent + 128, 0)
    height, width = image.shape[:2]
    path.write_bytes(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n" + f"-Y {height} +X {width}\n".encode() + pixels.tobytes())


def neutral(color):
    """three.js NeutralToneMapping, then sRGB."""
    start, desaturation = 0.8 - 0.04, 0.15
    low = color.min(-1, keepdims=True)
    color = color - np.where(low < 0.08, low - 6.25 * low * low, 0.04)
    peak = color.max(-1, keepdims=True)
    d = 1 - start
    squeezed = 1 - d * d / (peak + d - start)
    mix = 1 - 1 / (desaturation * (peak - squeezed) + 1)
    pressed = color * squeezed / np.maximum(peak, 1e-6) * (1 - mix) + squeezed * mix
    linear = np.clip(np.where(peak < start, color, pressed), 0, 1)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


def split_sun(image):
    """Flattens the sun into the sky around it; returns its direction and the irradiance it carried."""
    height, width = image.shape[:2]
    light = image @ LUMINANCE
    row, column = np.unravel_index(light.argmax(), light.shape)
    elevation = (0.5 - (np.arange(height) + 0.5) / height) * np.pi
    azimuth = (np.arange(width) + 0.5) / width * 2 * np.pi
    solid = np.cos(elevation) * (np.pi / height) * (2 * np.pi / width)
    e, a = elevation[row], azimuth[column]
    cosine = np.sin(elevation)[:, None] * np.sin(e) + np.cos(elevation)[:, None] * np.cos(e) * np.cos(azimuth - a)[None]
    ring = (cosine < np.cos(np.radians(10))) & (cosine > np.cos(np.radians(14)))
    around = np.median(image[ring], 0) * 1.5
    disc = cosine > np.cos(np.radians(10))
    excess = np.where(disc[..., None], np.maximum(image - around, 0), 0)
    irradiance = (excess * solid[:, None, None]).sum((0, 1))
    sky = image - excess
    up = np.clip(np.sin(elevation), 0, None)
    ambient = ((sky @ LUMINANCE) * (solid * up)[:, None]).sum()
    return sky, np.degrees(a), np.degrees(e), irradiance, ambient


def reduced(image, factor):
    height, width = image.shape[:2]
    return image.reshape(height // factor, factor, width // factor, factor, 3).mean((1, 3))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_place(source, name):
    file, exposure, sunny = PLACES[name]
    image = read_hdr(source / file)
    shown = np.concatenate([neutral(strip * exposure) for strip in np.array_split(image, 16)])
    picture = TARGET / f"place-{name}.webp"
    Image.fromarray(np.round(shown * 255).astype(np.uint8)).save(picture, quality=78, method=6)
    sky, azimuth, elevation, sun, ambient = split_sun(image) if sunny else (image, *[None] * 4)
    lighting = TARGET / f"place-{name}.hdr"
    write_hdr(lighting, reduced(sky, 8))
    values = {"source": file, "sha256": digest(source / file), "exposure": exposure}
    if sunny:
        strength = float(sun @ LUMINANCE)
        direct = strength * np.sin(np.radians(elevation))
        values["sun"] = {
            "azimuth_deg": round(float(azimuth), 1), "elevation_deg": round(float(elevation), 1),
            "irradiance": round(strength, 2), "color": [round(float(c / sun.max()), 3) for c in sun],
            # Share of the ground's light left where the sun is hidden.
            "shaded": round(float(ambient / (ambient + direct)), 3),
        }
    print(name, values, f"{picture.stat().st_size / 1e6:.2f} + {lighting.stat().st_size / 1e6:.2f} Mo")
    return {**values, "outputs": {path.name: digest(path) for path in (picture, lighting)}}


def cell_of(material):
    return next(cell for cell in CELLS if material.endswith(cell))


def pack(path, figure):
    """Header of four uint32 (vertices, indices, indices of the opaque part, 0), then positions (float32 × 3, mm),
    normals (int8 × 4), UVs (uint16 × 2, normalised) and indices (uint16)."""
    uv = figure["uv"].copy()
    corner = np.empty(len(uv), object)
    for triangle, material in zip(figure["tri"], figure["mat"]):
        corner[triangle] = cell_of(material)
    for cell, (x, y, size) in CELLS.items():
        chosen = corner == cell
        inside = np.clip(uv[chosen], 0.002, 0.998)
        # V goes down the sheet: the view uploads it unflipped.
        uv[chosen] = np.stack([(x + inside[:, 0] * size) / 2048, (y + (1 - inside[:, 1]) * size) / 1024], 1)
    rows = np.concatenate([np.round(figure["p"], 2), np.round(figure["n"] * 127), np.round(uv * 65535)], 1)
    unique, index = np.unique(rows, axis=0, return_inverse=True)
    if len(unique) > 65535:
        raise SystemExit(f"{path.name}: trop de sommets")
    cut = np.array([material.endswith("opacity") for material in figure["mat"]])
    order = np.concatenate([figure["tri"][~cut], figure["tri"][cut]])
    indices = index.reshape(-1)[order].astype("<u2")
    header = np.array([len(unique), indices.size, 3 * (~cut).sum(), 0], "<u4")
    normals = np.zeros((len(unique), 4), np.int8)
    normals[:, :3] = unique[:, 3:6]
    path.write_bytes(header.tobytes() + unique[:, :3].astype("<f4").tobytes() + normals.tobytes()
                     + unique[:, 6:8].astype("<u2").tobytes() + indices.tobytes())


def bled(image):
    """Hair colour carried under the cut-out, so that its edges do not take the colour of the empty sheet."""
    pixels = np.asarray(image, np.float32)
    weight = (pixels[..., 3:] / 255) ** 2
    total, share = pixels[..., :3] * weight, weight
    out, known = pixels[..., :3].copy(), pixels[..., 3] > 240
    for radius in (1, 2, 4, 8, 16, 32, 64, 128):
        for axis in (0, 1):
            total = total + np.roll(total, radius, axis) + np.roll(total, -radius, axis)
            share = share + np.roll(share, radius, axis) + np.roll(share, -radius, axis)
        ready = ~known & (share[..., 0] > 0.05)
        out[ready] = (total / np.maximum(share, 1e-6))[ready]
        known |= ready
    return Image.fromarray(np.dstack([out.clip(0, 255), pixels[..., 3]]).astype(np.uint8), "RGBA")


def build_figure(source, name, avatar, prefix):
    figure = dict(np.load(source / f"{name}.npz"))
    textures = source / avatar
    chairs = source / "outdoor_table_chair_set_01/textures"
    color = Image.new("RGBA", (2048, 1024), (128, 128, 128, 255))
    normal = Image.new("RGB", (1024, 512), (128, 128, 255))
    used = {cell_of(material) for material in np.unique(figure["mat"])}
    sources = [source / avatar / f"{avatar}.fbx"]
    for cell in sorted(used):
        x, y, size = CELLS[cell]
        if cell in ("chair", "table"):
            files = [chairs / f"outdoor_table_chair_set_01_{cell}_{kind}_1k.jpg" for kind in ("diff", "nor_gl")]
        else:
            files = [textures / f"{prefix}_{cell}_{kind}.tga" for kind in ("color", "normal")]
        sources += [file for file in files if file.exists()]
        sheet = Image.open(files[0]).convert("RGBA")
        if cell == "opacity":
            sheet = bled(sheet)
        # Colour and cut-out are reduced apart: PIL would weigh one by the other.
        bands = [band.resize((size, size), Image.Resampling.LANCZOS) for band in sheet.split()]
        color.paste(Image.merge("RGBA", bands), (x, y))
        if files[1].exists():
            half = Image.open(files[1]).convert("RGB").resize((size // 2, size // 2), Image.Resampling.LANCZOS)
            normal.paste(half, (x // 2, y // 2))
    outputs = [TARGET / f"figure-{name}{end}" for end in (".bin", "-color.webp", "-normal.jpg")]
    pack(outputs[0], figure)
    color.save(outputs[1], quality=84, method=6, exact=True)
    normal.save(outputs[2], quality=88, subsampling=0)
    print(name, [f"{path.name} {path.stat().st_size / 1e3:.0f} ko" for path in outputs])
    return {"sources": {str(file.relative_to(source)): digest(file) for file in sources},
            "outputs": {path.name: digest(path) for path in outputs}}


def build_plinth(source):
    Image.MAX_IMAGE_PIXELS = None
    color, normal = (Image.open(source / file).convert("RGB").crop(CONCRETE_CROP) for file in CONCRETE.values())
    outputs = [TARGET / "plinth-color.webp", TARGET / "plinth-normal.jpg"]
    color.save(outputs[0], quality=80, method=6)
    normal.resize((768, 768), Image.Resampling.LANCZOS).save(outputs[1], quality=85, subsampling=0)
    print("plinth", [f"{path.name} {path.stat().st_size / 1e3:.0f} ko" for path in outputs])
    return {"sources": {Path(file).name: digest(source / file) for file in CONCRETE.values()},
            "outputs": {path.name: digest(path) for path in outputs}}


def main(places, figures):
    manifest = json.loads((TARGET / "manifest.json").read_text())
    manifest["plinth"] = build_plinth(places)
    manifest["figures"] = {
        "standing": build_figure(figures, "standing", "Male_Adult_02", "m003"),
        "seated": build_figure(figures, "seated", "Female_Adult_08", "f008"),
    }
    manifest["places"] = {name: build_place(places, name) for name in PLACES}
    (TARGET / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*(Path(folder).resolve() for folder in sys.argv[1:]))
