"""Real dispatcher replies for an image whose exact mask is refused; temporary project, no solver."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw
from oxypanel.desktop_worker import dispatch


def call(operation, **fields):
    with redirect_stdout(io.StringIO()):
        return dispatch({"operation": operation, **fields})


with tempfile.TemporaryDirectory(prefix="acier-mask-repair-") as directory:
    base = Path(directory)
    os.environ["XDG_DATA_HOME"] = str(base / "data")
    source = base / "contacts.webp"
    image = Image.new("RGB", (60, 90), "black")
    drawing = ImageDraw.Draw(image)
    drawing.rectangle((10, 10, 29, 39), fill="white")
    drawing.rectangle((30, 40, 49, 79), fill="white")
    image.putpixel((12, 12), (0, 0, 0))
    image.putpixel((13, 13), (0, 0, 0))
    image.save(source, lossless=True)
    root = str(base / "project")
    project = call(
        "new_project", path=root, source=str(source), settings={"panel_width_mm": 600, "panel_height_mm": 900}
    )["project"]
    preview = call(
        "preview_import",
        path=root,
        expected_updated_utc=project["updated_utc"],
        expected_source_sha256=project["source"]["sha256"],
        expected_revision=None,
        panel=1,
        settings=project["settings"],
        raster=project["raster"],
    )
    print(json.dumps({"preview": preview, "analyze": call("analyze", path=root)}, ensure_ascii=False))
