"""Real JSON-line worker, raster engine and persisted files; no UI or fault engine."""

import json
import os
from pathlib import Path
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


with tempfile.TemporaryDirectory(prefix="acier-i304-worker-") as directory:
    base = Path(directory)
    environment = {**os.environ, "XDG_DATA_HOME": str(base / "app-data")}

    def request(operation, *, refused=False, **payload):
        value = {"operation": operation, **payload}
        requests.append(value)
        completed = subprocess.run(
            [str(repository / ".venv/bin/python"), "-I", "-u", "-m", "oxypanel.desktop_worker"],
            input=json.dumps(value),
            text=True,
            capture_output=True,
            timeout=100,
            cwd=repository,
            env=environment,
        )
        events = [json.loads(line) for line in completed.stdout.splitlines()]
        assert completed.returncode == (2 if refused else 0), (events, completed.stderr)
        assert not refused or not any(event["event"] == "result" for event in events)
        return next(event["data"] for event in events if event["event"] == ("error" if refused else "result"))

    source = base / "source.png"
    with Image.new("RGB", (40, 80), "black") as image:
        ImageDraw.Draw(image).rectangle((10, 20, 29, 59), fill="white")
        image.save(source)
    original = source.read_bytes()
    root = base / "project"
    created = request(
        "new_project", path=str(root), source=str(source), settings={"panel_width_mm": 100, "panel_height_mm": 200}
    )
    analyzed = request("analyze", path=str(root))
    contract = analyzed["source_import"]["contract"]
    receipt = contract["preprocessing"][2]
    revision = next(
        item for item in analyzed["project"]["revisions"] if item["id"] == analyzed["project"]["active_revision"]
    )
    folder = root / revision["directory"]
    check(
        "real worker accepts pinned isolated VTracer receipt",
        receipt["kind"] == "RasterVectorization"
        and receipt["version"] == "0.6.15"
        and receipt["normalization"]["passed"] is True,
    )
    check(
        "original bytes and receipt input identity are retained",
        source.read_bytes() == original
        and receipt["source_sha256"]
        == file_digest(source)
        == contract["original"]["sha256"]
        == contract["input"]["sha256"],
    )
    check(
        "physical mapping remains uniform and explicit",
        contract["physical_mapping"]["mm_per_unit"] == 2.5
        and receipt["mm_per_pixel"] == receipt["mm_per_pixel_y"] == 2.5,
    )
    check(
        "all three conversion pieces match their size and digest",
        all(
            (folder / item["path"]).stat().st_size == item["bytes"]
            and file_digest(folder / item["path"]) == item["sha256"]
            for item in receipt["artifacts"].values()
        ),
    )
    check(
        "canonical pixel SVG and physical panel preserve one hole",
        'width="40px"' in (folder / "traced.svg").read_text()
        and receipt["normalization"]["holes"] == 1
        and analyzed["panels"][0]["geometry_status"] != "rejected"
        and analyzed["panels"][0]["dxf_roundtrip"]["passed"],
    )
    check(
        "reopening preserves the verified receipt",
        request("open_project", path=str(root))["source_import"] == analyzed["source_import"],
    )
    backup = request("backup_project", path=str(root), destination=str(base / "backup.zip"))
    restored = request("restore_project", archive=backup["archive"], destination=str(base / "restored"))
    check(
        "portable backup restores the conversion pieces and receipt",
        request("open_project", path=restored["directory"])["source_import"] == analyzed["source_import"],
    )
    exported = request(
        "export_cutting_package",
        path=str(root),
        destination=str(base / "dossier.zip"),
        expected_revision=revision["id"],
        quantity=2,
    )
    package = inspect_package(base / "dossier.zip")
    check(
        "real raster package remains reread and for review with exact quantity",
        exported["archive_verified"]
        and package["quantity_per_panel"] == 2
        and package["purpose"] == "review_and_quote_not_manufacturing_authorization",
    )
    for name, prepare, code in (
        ("broken", lambda p: p.write_bytes(b"not PNG"), "raster_invalid"),
        ("too-wide", lambda p: Image.new("RGB", (8193, 1), "black").save(p), "raster_limit"),
    ):
        invalid_source = base / (name + ".png")
        prepare(invalid_source)
        invalid_root = base / name
        request("new_project", path=str(invalid_root), source=str(invalid_source))
        before = (invalid_root / "project.json").read_bytes()
        error = request("analyze", refused=True, path=str(invalid_root))
        check(
            name + " returns structured refusal and publishes no revision",
            error["code"] == code
            and (invalid_root / "project.json").read_bytes() == before
            and not list(invalid_root.rglob("traced*"))
            and not list(invalid_root.rglob(".vectorization-*")),
        )
    check(
        "unrelated valid project remains unchanged by refused imports",
        request("open_project", path=str(root))["source_import"] == analyzed["source_import"],
    )
    (proof / "raster-receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    (proof / "backend-requests.json").write_text(json.dumps(requests, ensure_ascii=False, indent=2) + "\n")
    (proof / "backend-checks.json").write_text(
        json.dumps(
            {
                "passed": len(checks),
                "checks": checks,
                "scope": "real JSON worker and VTracer; temporary projects; no UI or human session",
                "native_ui_tested": False,
                "human_session_performed": False,
                "solvers_run": False,
                "original_sha256": created["project"]["source"]["sha256"],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
