"""Read-only review of production code; all projects live in a temporary directory."""

from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from oxypanel import projects
from oxypanel.import_framing import Framing, set_framing
from oxypanel.model import InputError, Settings
from oxypanel.site_conditions import default_site


def main():
    with tempfile.TemporaryDirectory(prefix="acier-review-framing-") as directory:
        base = Path(directory)
        os.environ["XDG_DATA_HOME"] = str(base / "data")
        source = base / "plate.svg"
        source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 500"><rect width="500" height="500"/></svg>')
        root = base / "project"
        site = {**default_site(), "supports": "ground_stakes", "embedment_mm": 200}
        created = projects.new_project(root, source, asdict(Settings(panel_width_mm=500, panel_height_mm=500)), site=site)
        before = created["project"]
        dimensions = {"panel_width_mm": 500, "panel_height_mm": 100, "panels": 1, "gap_mm": 0}
        configured = None
        try:
            projects.configure(root, {**before["settings"], **dimensions}, before["mechanical"], before["raster"])
        except InputError as error:
            configured = str(error)
        framed = set_framing(root, before["updated_utc"], before["source"]["sha256"], asdict(Framing(mode="place")), dimensions)
        _, persisted = projects.load(root)
        analysis_error = None
        try:
            projects.analyze_project(root)
        except InputError as error:
            analysis_error = str(error)
        print(json.dumps({
            "configure_rejected": configured,
            "set_framing_accepted_height": framed["project"]["settings"]["panel_height_mm"],
            "persisted_height": persisted["settings"]["panel_height_mm"],
            "persisted_embedment": persisted["site"]["embedment_mm"],
            "analysis_error": analysis_error,
        }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
