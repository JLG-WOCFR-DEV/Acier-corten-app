"""Real `motif_gaps` responses, and `motif_gaps.estimate` on framings the interface must reproduce."""

from contextlib import redirect_stdout
from dataclasses import asdict
import io
import json
import os
from pathlib import Path
import tempfile

from oxypanel.desktop_worker import dispatch
from oxypanel.import_framing import Framing, mapping
from oxypanel.model import Settings
from oxypanel.motif_gaps import estimate

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">'
    + "".join(f'<rect x="{x}" y="20" width="10" height="10"/>' for x in (20, 31, 43.5, 58, 80))
    + "".join(f'<circle cx="{x}" cy="60" r="6"/>' for x in (30, 44, 62))
    + '<rect x="120" y="40" width="1.2" height="30"/><rect x="150" y="6" width="20" height="10"/>'
    + '<polygon points="150,60 156,50 162,60 172,62 162,66 156,80 152,66 140,64"/></svg>'
)
# The same cutouts as evenodd holes of one plate: the motif is the metal.
METAL = SVG.replace(
    '<rect x="20"', '<path fill-rule="evenodd" d="M2 2H198V98H2Z"/><rect fill="white" x="20"', 1
).replace("<rect x=", '<rect fill="white" x=').replace("<circle", '<circle fill="white"').replace(
    "<polygon", '<polygon fill="white"'
)
ONE = {"panel_width_mm": 400, "panel_height_mm": 200, "panels": 1, "gap_mm": 0}
TWO = {"panel_width_mm": 190, "panel_height_mm": 200, "panels": 2, "gap_mm": 20}
THREE = {"panel_width_mm": 120, "panel_height_mm": 200, "panels": 3, "gap_mm": 20}
NORMAL = {"bridge_mm": 8.0, "border_mm": 6.0, "hole_mm": 3.0}
WIDE = {"bridge_mm": 70.0, "border_mm": 20.0, "hole_mm": 30.0}
FRAMINGS = [
    (ONE, NORMAL, dict(mode="place", zoom=0.9)),
    (ONE, NORMAL, dict(mode="place", zoom=0.5, position_x=0.3, position_y=0.7)),
    (ONE, NORMAL, dict(mode="place", zoom=0.2, position_x=0.2, position_y=0.2)),
    (ONE, NORMAL, dict(mode="place", zoom=0.02)),
    (ONE, NORMAL, dict(mode="pad", margin=0.1)),
    (ONE, NORMAL, dict(mode="crop")),
    (ONE, NORMAL, dict(mode="adapt")),
    (ONE, NORMAL, dict(mode="crop", zoom=1.6, position_x=0.33, position_y=0.4)),
    (ONE, NORMAL, dict(mode="place", zoom=1.3, position_x=0.7, position_y=0.5)),
    (ONE, NORMAL, dict(mode="place", zoom=0.9, position_x=0.08, position_y=0.5)),
    (ONE, WIDE, dict(mode="place", zoom=0.9, position_x=0.08, position_y=0.5)),
    (TWO, WIDE, dict(mode="place", zoom=0.95)),
    (TWO, NORMAL, dict(mode="crop", zoom=1.2, position_x=0.6, position_y=0.5)),
    (THREE, WIDE, dict(mode="place", zoom=1.0)),
    (THREE, NORMAL, dict(mode="place", zoom=3.0, position_x=0.4, position_y=0.3)),
]

records, cases = [], []
with tempfile.TemporaryDirectory(prefix="acier-motif-gaps-") as directory:
    base = Path(directory)
    os.environ["XDG_DATA_HOME"] = str(base / "data")

    def call(operation, **payload):
        request = {"operation": operation, **payload}
        with redirect_stdout(io.StringIO()):
            response = dispatch(request)
        records.append({"request": request, "response": response})
        return response

    for motif, text in (("cut", SVG), ("metal", METAL)):
        source = base / f"{motif}.svg"
        source.write_text(text)
        project = call("new_project", path=str(base / motif), source=str(source))
        info = project["input_metadata"]
        # A reach too short for the last framing: the estimate must say it does not cover the thresholds.
        short = call("motif_gaps", path=project["path"], motif=motif, reach=3)
        table = call("motif_gaps", path=project["path"], motif=motif, reach=400)
        for dimensions, thresholds, options in [*FRAMINGS, (ONE, NORMAL, dict(mode="place", zoom=0.9))]:
            if len(cases) % (len(FRAMINGS) + 1) == len(FRAMINGS):
                table = short
            settings = Settings(**dimensions)
            framing = {"schema_version": 1, "source_sha256": "0" * 64, "options": asdict(Framing(motif=motif, **options))}
            scale, _, _, _, x, y = mapping(info, settings, framing)["source_matrix"]
            cases.append({
                "table": next(k for k, r in enumerate(records) if r["response"] is table),
                "motif": motif,
                "source": info["viewport"][2:],
                "options": framing["options"],
                "dimensions": dimensions,
                "thresholds": thresholds,
                "placement": {"scale": scale, "x": x, "y": y},
                "expected": estimate(table, scale, (x, y), settings, **thresholds),
            })
    from PIL import Image

    image = base / "image.png"
    Image.new("RGB", (80, 40), "white").save(image)
    project = call("new_project", path=str(base / "image"), source=str(image))
    call("motif_gaps", path=project["path"], motif="cut", reach=5)

print(json.dumps({"records": records, "cases": cases}))
