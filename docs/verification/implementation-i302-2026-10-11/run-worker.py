"""Real JSON worker recipe; browser parameters, frozen sources and export rereads."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw
from oxypanel.cutting_package import inspect_package
from oxypanel.mechanical_case import file_digest

proof = Path(__file__).resolve().parent
repository = proof.parents[2]
checks, requests = [], []


def check(name, condition):
    assert condition, name
    checks.append(name)
    print(name, flush=True)


with tempfile.TemporaryDirectory(prefix="acier-i302-worker-") as directory:
    base = Path(directory)
    environment = {**os.environ, "XDG_DATA_HOME": str(base / "data")}

    def request(operation, refused=False, **payload):
        body = {"operation": operation, **payload}
        requests.append(body)
        completed = subprocess.run(
            [str(repository / ".venv/bin/python"), "-I", "-u", "-m", "oxypanel.desktop_worker"],
            input=json.dumps(body),
            text=True,
            capture_output=True,
            cwd=repository,
            env=environment,
            timeout=100,
        )
        events = [json.loads(line) for line in completed.stdout.splitlines()]
        assert completed.returncode == (2 if refused else 0), (operation, events, completed.stderr)
        assert not refused or not any(e["event"] == "result" for e in events)
        return next(e["data"] for e in events if e["event"] == ("error" if refused else "result"))

    source = base / "motif.png"
    image = Image.new("RGBA", (480, 240), "black")
    drawing = ImageDraw.Draw(image)
    for x in (80, 240, 400):
        drawing.ellipse((x - 38, 65, x + 38, 175), fill=(0, 0, 0, 0))
    image.save(source, dpi=(600, 600))
    original = source.read_bytes()
    current = request("new_project", path=str(base / "project"), source=str(source))
    root = current["path"]
    check(
        "raster DPI does not assign physical dimensions",
        current["project"]["settings"]["panel_width_mm"] == 900
        and current["input_metadata"]["physical_size_from_file"] is None,
    )
    crop = {"mode": "crop", "position_x": 0.5, "position_y": 0.5, "zoom": 1, "margin": 0}
    dimensions = {"panel_width_mm": 100, "panel_height_mm": 100, "panels": 3, "gap_mm": 10}

    def frame(options, target):
        return request(
            "set_import_framing",
            path=root,
            expected_updated_utc=current["project"]["updated_utc"],
            expected_source_sha256=current["project"]["source"]["sha256"],
            options=options,
            dimensions=target,
        )

    current = frame(crop, dimensions)
    current = request("analyze", path=root)
    contract = current["source_import"]["contract"]
    check(
        "crop uses a uniform reversible physical mapping and declares clipping",
        contract["framing"]["clipped"]
        and contract["physical_mapping"]["matrix"][0] == contract["physical_mapping"]["matrix"][3]
        and contract["framing"]["recovery"] == "input",
    )
    check(
        "all three panels and exact gaps are checked",
        len(current["panels"]) == 3
        and [w["bounds_mm"][0] for w in contract["panel_windows"]] == [0, 110, 220]
        and all(p["geometry_status"] != "rejected" and p["dxf_roundtrip"]["passed"] for p in current["panels"]),
    )
    exported = request(
        "export_cutting_package",
        path=root,
        destination=str(base / "dossier.zip"),
        expected_revision=current["project"]["active_revision"],
        quantity=2,
    )
    package = inspect_package(base / "dossier.zip")
    check(
        "real quote package contains three panels with two copies and reread files",
        exported["archive_verified"]
        and len(package["panels"]) == 3
        and package["quantity_per_panel"] == 2
        and all(r["svg"]["passed"] and r["dxf"]["passed"] for r in package["rereads"]),
    )
    (proof / "exports").mkdir(exist_ok=True)
    shutil.copyfile(base / "dossier.zip", proof / "exports/dossier-trois-panneaux.zip")
    before = (Path(root) / "project.json").read_bytes()
    error = request(
        "set_import_framing",
        refused=True,
        path=root,
        expected_updated_utc="obsolete",
        expected_source_sha256=file_digest(source),
        options=crop,
        dimensions=dimensions,
    )
    check(
        "stale project context refuses writes without replacing the recorded framing",
        error["code"] == "import_framing_conflict" and (Path(root) / "project.json").read_bytes() == before,
    )
    current = frame({**crop, "mode": "pad", "margin": 0.1}, dimensions)
    check(
        "a changed framing leaves the previous contract stale until analysis",
        current["project"]["dirty"] and current["source_import"]["state"] == "stale",
    )
    request(
        "export_cutting_package",
        refused=True,
        path=root,
        destination=str(base / "stale.zip"),
        expected_revision=current["project"]["active_revision"],
        quantity=1,
    )
    check("stale geometry cannot produce an accepted quote package", not (base / "stale.zip").exists())
    current = request("analyze", path=root)
    check(
        "pad keeps the complete source and declares void margins",
        not current["source_import"]["contract"]["framing"]["clipped"]
        and current["source_import"]["contract"]["framing"]["margin_fill"] == "void",
    )
    browser_request = json.loads((proof / "browser-adapt-request.json").read_text())
    current = frame(browser_request["options"], browser_request["dimensions"])
    current = request("analyze", path=root)
    check(
        "the browser selected adapted format is really analyzed by the JSON worker",
        current["project"]["settings"]["panel_height_mm"] == 160
        and current["source_import"]["contract"]["framing"]["options"] == browser_request["options"]
        and current["source_import"]["contract"]["physical_mapping"]["matrix"] == [2 / 3, 0, 0, 2 / 3, 0, 0],
    )
    check(
        "no framing rewrites original pixels or source identity",
        original == source.read_bytes() == (Path(root) / current["project"]["source"]["path"]).read_bytes()
        and current["source_import"]["contract"]["original"]["sha256"] == file_digest(source),
    )
    backup = request("backup_project", path=root, destination=str(base / "backup.zip"))
    restored = request("restore_project", archive=backup["archive"], destination=str(base / "restored"))
    check(
        "backup restores the selected framing and its complete contract",
        request("open_project", path=restored["directory"])["source_import"] == current["source_import"],
    )
    (proof / "framed-source-import.json").write_text(
        json.dumps(current["source_import"]["contract"], ensure_ascii=False, indent=2) + "\n"
    )
    (proof / "package-manifest.json").write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n")
    (proof / "backend-requests.json").write_text(json.dumps(requests, ensure_ascii=False, indent=2) + "\n")
    (proof / "backend-checks.json").write_text(
        json.dumps(
            {
                "passed": len(checks),
                "checks": checks,
                "scope": "real JSON-line Python worker and VTracer, isolated filesystem; browser choices reused with current project identity",
                "native_ui_tested": False,
                "human_session_performed": False,
                "solvers_run": False,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
