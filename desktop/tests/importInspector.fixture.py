"""Real raster inspector responses, framing and publication; browser transport simulated."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile

from PIL import Image, ImageDraw
from oxypanel import projects
from oxypanel.desktop_worker import dispatch

with tempfile.TemporaryDirectory(prefix="acier-inspector-") as directory:
    base = Path(directory)
    os.environ["XDG_DATA_HOME"] = str(base / "data")
    records = []

    def call(operation, **fields):
        payload = {"operation": operation, **fields}
        context = (
            projects.load(fields["path"])[1]["updated_utc"]
            if fields.get("path") and (Path(fields["path"]) / "project.json").is_file()
            else None
        )
        with redirect_stdout(io.StringIO()):
            value = dispatch(payload)
        row = json.loads(json.dumps({"request": payload, "response": value, "context_updated_utc": context}))
        records.append(row)
        return row["response"]

    source = base / "image.png"
    image = Image.new("RGB", (640, 320), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((20, 20, 619, 299), fill="black")
    draw.rectangle((80, 80, 559, 239), fill="white")
    for x, color in [(100, 135), (240, 150), (380, 170)]:
        draw.rectangle((x, 100, x + 79, 219), fill=(color, color, color))
    image.save(source)
    initial = call(
        "new_project",
        path=str(base / "project"),
        source=str(source),
        settings={"panel_width_mm": 320, "panel_height_mm": 160},
    )
    p = initial["project"]
    raster = {**p["raster"], "dust_area_mm2": 0, "smoothing_mm": 0, "simplify_mm": 0}
    initial = call("configure", path=initial["path"], settings=p["settings"], mechanical=p["mechanical"], raster=raster)
    snapshot = call("analyze", path=initial["path"])
    p = snapshot["project"]

    def compare(snapshot, raster):
        p = snapshot["project"]
        return call(
            "preview_import",
            path=snapshot["path"],
            expected_updated_utc=p["updated_utc"],
            expected_source_sha256=p["source"]["sha256"],
            expected_revision=p["active_revision"],
            settings=p["settings"],
            raster=raster,
            panel=1,
        )

    def prepare(raster):
        return call(
            "prepare_import_candidate",
            path=snapshot["path"],
            expected_updated_utc=p["updated_utc"],
            expected_source_sha256=p["source"]["sha256"],
            expected_revision=p["active_revision"],
            settings=p["settings"],
            mechanical=p["mechanical"],
            raster=raster,
            normalize_svg=False,
        )

    for threshold in [128, 129, 140, 160, 180]:
        compare(snapshot, {**raster, "threshold": threshold})
    final_raster = {**raster, "threshold": 180, "dust_area_mm2": 0.1}
    compare(snapshot, final_raster)
    prepare({**raster, "threshold": 180})
    prepared = prepare(final_raster)
    applied = call(
        "apply_import_candidate",
        path=snapshot["path"],
        candidate=prepared["id"],
        candidate_sha256=prepared["sha256"],
        expected_updated_utc=p["updated_utc"],
        expected_source_sha256=p["source"]["sha256"],
        expected_revision=p["active_revision"],
    )
    compare(applied, applied["project"]["raster"])
    a = applied["project"]
    framed = call(
        "set_import_framing",
        path=applied["path"],
        expected_updated_utc=a["updated_utc"],
        expected_source_sha256=a["source"]["sha256"],
        options={"mode": "pad", "position_x": 0.5, "position_y": 0.5, "zoom": 1, "margin": 0.1},
        dimensions={"panel_width_mm": 320, "panel_height_mm": 160, "panels": 1, "gap_mm": 30},
    )
    framed = call("analyze", path=applied["path"])
    compare(framed, framed["project"]["raster"])
    result = {
        "snapshot": snapshot,
        "records": records,
        "final_raster": final_raster,
        "applied": applied,
        "framed": framed,
        "scope": "real dispatcher, fixed raster, contexts and publications; UI transport/framing/application simulated",
    }
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
else:
    print(json.dumps(result, ensure_ascii=False))
