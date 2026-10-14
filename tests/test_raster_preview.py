import base64
import io
from pathlib import Path

import pytest
from PIL import Image

from oxypanel import projects
from oxypanel.raster import _vectorize


@pytest.mark.parametrize("kind", ["alpha", "exif"])
@pytest.mark.parametrize("black_is_metal", [True, False])
def test_snapshot_matches_vectorizer_orientation_and_alpha(tmp_path, kind, black_is_metal):
    if kind == "alpha":
        source = tmp_path / "transparent.png"
        image = Image.new("RGBA", (20, 10), (0, 0, 0, 0))
        for x in range(10):
            for y in range(10):
                image.putpixel((x, y), (0, 0, 0, 255))
        image.save(source)
        expected_size = (20, 10)
    else:
        source = tmp_path / "rotated.jpg"
        image = Image.new("RGB", (10, 20), "white")
        for x in range(10):
            for y in range(10):
                image.putpixel((x, y), (0, 0, 0))
        exif = Image.Exif()
        exif[274] = 6
        image.save(source, exif=exif)
        expected_size = (20, 10)

    original = source.read_bytes()
    snapshot = projects.new_project(tmp_path / "project", source)
    encoded = snapshot["original_image"].split(",", 1)[1]
    with Image.open(io.BytesIO(base64.b64decode(encoded))) as preview:
        preview.load()
        assert preview.size == expected_size
        assert preview.mode == "RGB"
        # Source comparison stays in source polarity; inversion belongs to the mask.
        expected = preview.convert("L")
        if not black_is_metal:
            from PIL import ImageOps
            expected = ImageOps.invert(expected)
        expected = expected.point(lambda value: 0 if value < 128 else 255, mode="1")

    target = tmp_path / "vectorized.svg"
    metadata = _vectorize(source, target, black_is_metal=black_is_metal)
    with Image.open(target.with_suffix(".binary.png")) as binary:
        assert binary.size == expected_size
        assert binary.tobytes() == expected.tobytes()
    assert (metadata["width_px"], metadata["height_px"]) == expected_size
    assert source.read_bytes() == original
    stored = Path(snapshot["path"]) / snapshot["project"]["source"]["path"]
    assert stored.read_bytes() == original


def test_large_preview_is_bounded_without_rewriting_source(tmp_path):
    source = tmp_path / "large.png"
    Image.new("RGBA", (1600, 800), (0, 0, 0, 0)).save(source)
    original = source.read_bytes()
    snapshot = projects.new_project(tmp_path / "project", source)
    with Image.open(io.BytesIO(base64.b64decode(snapshot["original_image"].split(",", 1)[1]))) as preview:
        assert preview.size == (800, 400)
        assert preview.getpixel((0, 0)) == (255, 255, 255)
    assert source.read_bytes() == original
