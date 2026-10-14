"""Real dispatcher snapshots for the import contracts; temporary files, no solver."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile

from PIL import Image
from shapely.geometry import box
from oxypanel.desktop_worker import dispatch
from oxypanel.dxf import write_dxf


def capture(base):
    records = []

    def call(operation, **fields):
        with redirect_stdout(io.StringIO()):
            result = dispatch({"operation": operation, **fields})
        records.append({"operation": operation, "response": deepcopy(result)})
        return result

    svg = base / "motif.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="200mm" viewBox="10 20 50 100"><rect x="10" y="20" width="50" height="100"/></svg>'
    )
    raster = base / "portrait.jpg"
    image = Image.new("RGB", (40, 20), "black")
    exif = image.getexif()
    exif[274] = 6
    image.save(raster, exif=exif)
    dxf = base / "part.dxf"
    write_dxf(dxf, box(10, 20, 90, 180), 200)
    for source in (svg, raster, dxf):
        root = str(base / source.stem)
        call("new_project", path=root, source=str(source), settings={"panel_width_mm": 100, "panel_height_mm": 200})
        analyzed = call("analyze", path=root)
        project = analyzed["project"]
        project["settings"]["panel_width_mm"] = 200
        project["settings"]["panel_height_mm"] = 400
        call("configure", path=root, **{key: project[key] for key in ("settings", "raster", "mechanical")})
    broken = base / "broken.png"
    broken.write_bytes(b"not pixels")
    call("new_project", path=str(base / "unchecked"), source=str(broken))
    return records


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="acier-import-contract-") as directory:
        print(json.dumps(capture(Path(directory)), ensure_ascii=False))
