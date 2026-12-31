"""Real dispatcher replies for a rust panel photographed in front of foliage; temporary project, no solver."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image, ImageDraw
from oxypanel.desktop_worker import dispatch


def call(operation, **fields):
    with redirect_stdout(io.StringIO()):
        return dispatch({"operation": operation, **fields})


with tempfile.TemporaryDirectory(prefix="acier-image-reading-") as directory:
    base = Path(directory)
    os.environ["XDG_DATA_HOME"] = str(base / "data")
    source = base / "photo.png"
    mask = Image.new("1", (120, 240), 1)
    drawing = ImageDraw.Draw(mask)
    for row in range(6):
        for column in range(2):
            drawing.ellipse((14 + 50 * column, 12 + 37 * row, 54 + 50 * column, 40 + 37 * row), fill=0)
    scene = np.where(np.asarray(mask)[..., None], (150, 80, 50), (62, 112, 50)).astype(float)
    scene *= np.linspace(0.7, 1.25, 240)[:, None, None]
    Image.fromarray(np.clip(scene, 0, 255).astype(np.uint8)).save(source)
    root = str(base / "project")
    created = call(
        "new_project", path=root, source=str(source), settings={"panel_width_mm": 600, "panel_height_mm": 1200}
    )
    project = created["project"]
    readings = call(
        "suggest_readings",
        path=root,
        expected_source_sha256=project["source"]["sha256"],
        settings=project["settings"],
    )
    best = {key: readings["readings"][0][key] for key in ("reading", "threshold", "invert")}

    def preview(raster):
        return call(
            "preview_import",
            path=root,
            expected_updated_utc=project["updated_utc"],
            expected_source_sha256=project["source"]["sha256"],
            expected_revision=None,
            panel=1,
            settings=project["settings"],
            raster=raster,
        )

    doubtful = {**project["raster"], "threshold": 96}
    previews = {"doubtful": preview(doubtful), "chosen": preview({**project["raster"], **best})}
    call("configure", path=root, settings=project["settings"], mechanical=project["mechanical"], raster=doubtful)
    warned = call("analyze", path=root)
    call(
        "configure",
        path=root,
        settings=project["settings"],
        mechanical=project["mechanical"],
        raster={**project["raster"], **best},
    )
    print(
        json.dumps(
            {
                "created": created,
                "readings": readings,
                **previews,
                "warned": warned,
                "analyze": call("analyze", path=root),
            },
            ensure_ascii=False,
        )
    )
