"""Real dispatcher snapshots; optional static data for the declared browser fixture."""

from contextlib import redirect_stdout
from dataclasses import asdict
import io
import json
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw
from oxypanel.desktop_worker import dispatch
from oxypanel.import_framing import Framing

records = []
with tempfile.TemporaryDirectory(prefix="acier-framing-contracts-") as directory:
    base = Path(directory)
    os.environ["XDG_DATA_HOME"] = str(base / "data")

    def call(operation, **payload):
        request = {"operation": operation, **payload}
        with redirect_stdout(io.StringIO()):
            response = dispatch(request)
        records.append({"request": request, "response": response})
        return response

    for kind in ("alpha", "exif"):
        source = base / ("image.png" if kind == "alpha" else "image.jpg")
        image = Image.new(
            "RGBA" if kind == "alpha" else "RGB", (480, 240), (0, 0, 0, 0) if kind == "alpha" else "white"
        )
        drawing = ImageDraw.Draw(image)
        drawing.rectangle((20, 20, 460, 220), fill="black")
        for x in (100, 240, 380):
            drawing.ellipse((x - 38, 65, x + 38, 175), fill=(0, 0, 0, 0) if kind == "alpha" else "white")
        if kind == "alpha":
            image.save(source)
        else:
            exif = Image.Exif()
            exif[274] = 6
            image.save(source, exif=exif, quality=100)
        current = call(
            "new_project",
            path=str(base / kind),
            source=str(source),
            settings={"panel_width_mm": 100, "panel_height_mm": 100, "panels": 3, "gap_mm": 10},
        )
        for mode in ("crop", "pad", "adapt"):
            info = current["input_metadata"]
            dimensions = {"panel_width_mm": 100, "panel_height_mm": 100, "panels": 3, "gap_mm": 10}
            if mode == "adapt":
                dimensions["panel_height_mm"] = 320 * info["height"] / info["width"]
            current = call(
                "set_import_framing",
                path=current["path"],
                expected_updated_utc=current["project"]["updated_utc"],
                expected_source_sha256=current["project"]["source"]["sha256"],
                options=asdict(Framing(mode, margin=0.1 if mode == "pad" else 0)),
                dimensions=dimensions,
            )
            current = call("analyze", path=current["path"])
    logo = base / "logo.svg"
    logo.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="256px" height="256px" viewBox="10 10 256 256">'
        '<path d="M10 10H266V266H10Z M60 60V216H216V60Z" fill-rule="evenodd"/></svg>'
    )
    current = call("new_project", path=str(base / "svg"), source=str(logo))
    for motif in ("cut", "metal"):
        current = call(
            "set_import_framing",
            path=current["path"],
            expected_updated_utc=current["project"]["updated_utc"],
            expected_source_sha256=current["project"]["source"]["sha256"],
            options=asdict(Framing("place", 0.4, 0.3, 0.5, motif=motif)),
            dimensions={"panel_width_mm": 900, "panel_height_mm": 1800, "panels": 2, "gap_mm": 30},
        )
        current = call("analyze", path=current["path"])
data = {
    "scope": "real dispatcher and VTracer, temporary projects, no UI or solver",
    "records": records,
    "snapshot": records[0]["response"],
}
if len(sys.argv) > 1:
    browser = {
        "scope": data["scope"],
        "snapshot": data["snapshot"],
        "svg_snapshot": next(
            row["response"] for row in records
            if row["request"]["operation"] == "new_project"
            and row["response"].get("input_metadata", {}).get("format") == "svg"
        ),
    }
    Path(sys.argv[1]).write_text(json.dumps(browser, ensure_ascii=False, indent=2) + "\n")
else:
    print(json.dumps(data, ensure_ascii=False))
