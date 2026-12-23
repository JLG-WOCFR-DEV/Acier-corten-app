"""Real dispatcher replies for a panel photographed at an angle; temporary project, no solver."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw
from oxypanel.desktop_worker import dispatch
from oxypanel.straighten import homography

CORNERS = [[0.2, 0.1], [0.75, 0.22], [0.72, 0.8], [0.22, 0.95]]
DIMENSIONS = {"panel_width_mm": 600, "panel_height_mm": 1200, "panels": 1, "gap_mm": 0}


def call(operation, **fields):
    with redirect_stdout(io.StringIO()):
        return dispatch({"operation": operation, **fields})


with tempfile.TemporaryDirectory(prefix="acier-straighten-") as directory:
    base = Path(directory)
    os.environ["XDG_DATA_HOME"] = str(base / "data")
    size = (900, 1100)
    a, b, c, d, e, f, g, h = homography([(x * size[0], y * size[1]) for x, y in CORNERS])

    def seen(u, v):
        w = g * u + h * v + 1
        return ((a * u + b * v + c) / w, (d * u + e * v + f) / w)

    picture = Image.new("RGB", size, "white")
    drawing = ImageDraw.Draw(picture)
    drawing.polygon([seen(*p) for p in ((0, 0), (1, 0), (1, 1), (0, 1))], fill="black")
    for row in range(4):
        for column in range(2):
            u, v = 0.1 + 0.45 * column, 0.05 + 0.24 * row
            hole = ((u, v), (u + 0.35, v), (u + 0.35, v + 0.18), (u, v + 0.18))
            drawing.polygon([seen(*p) for p in hole], fill="white")
    source = base / "photo.png"
    picture.save(source)
    root = str(base / "project")
    created = call("new_project", path=root, source=str(source), settings={"panel_width_mm": 600, "panel_height_mm": 1200})

    def request(snapshot):
        return {
            "operation": "straighten_photo",
            "path": root,
            "expected_updated_utc": snapshot["project"]["updated_utc"],
            "expected_source_sha256": snapshot["project"]["source"]["sha256"],
            "corners": CORNERS,
            "dimensions": DIMENSIONS,
        }

    sent = request(created)
    straightened = call(**sent)
    analysed = call("analyze", path=root)
    undone = call("undo", path=root)
    print(
        json.dumps(
            {
                "request": sent,
                "created": created,
                "straightened": straightened,
                "analysed": analysed,
                "undone": undone,
                "homography": homography([(x * 900, y * 1100) for x, y in CORNERS]),
            },
            ensure_ascii=False,
        )
    )
