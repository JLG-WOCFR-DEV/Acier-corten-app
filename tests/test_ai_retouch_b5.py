"""Roadmap B5: AI retouch handoff disclosure, archive SHA-256 check on reopen and targeted failure recovery."""
import shutil

from PIL import Image, ImageDraw, ImageOps
import pytest

from oxypanel import ai_retouch, corrections, desktop_worker, projects
from oxypanel.mechanical_case import file_digest, write_json
from oxypanel.model import InputError


def _setup_project(tmp_path):
    svg = tmp_path / "motif.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
        '<path fill-rule="evenodd" d="M0 0H200V300H0Z M20 20H180V147H20Z M20 153H130V280H20Z M140 220H170V260H140Z"/></svg>',
        encoding="utf8",
    )
    proj = tmp_path / "project"
    projects.new_project(
        proj,
        svg,
        {
            "panel_width_mm": 200.0,
            "panel_height_mm": 300.0,
            "thickness_mm": 3.0,
            "ligament_alert_mm": 10.0,
            "hole_alert_mm": 3.0,
            "tolerance_mm": 0.15,
        },
    )
    write_json(
        proj / "cutting-brief.json",
        {
            "schema_version": 1,
            "kind": "CuttingBrief",
            "prompt": "Panneau bambou B5",
            "description": "Test B5",
            "spec": {
                "width_mm": 200.0,
                "height_mm": 300.0,
                "thickness_mm": 3.0,
                "bridge_mm": 10.0,
                "hole_mm": 3.0,
                "border_mm": 20.0,
                "tolerance_mm": 0.15,
                "process": "laser",
                "material": "Acier Corten A",
                "supplier": "Oxymax",
                "protected_zones": [[0.0, 0.0, 18.0, 18.0]],
            },
            "source_sha256": file_digest(svg),
        },
    )
    projects.analyze_project(proj)
    return proj


def _draw_retouched_png(path, *, widen_bridge=True, stray_outside=True, corrupt_leaf_box=True):
    scale = 4
    img = Image.new("RGB", (200 * scale, 300 * scale), "black")
    draw = ImageDraw.Draw(img)
    upper_bottom = 147 * scale if not widen_bridge else 142 * scale
    draw.rectangle([20 * scale, 20 * scale, 180 * scale, upper_bottom], fill="white")
    draw.rectangle([20 * scale, 153 * scale, 130 * scale, 280 * scale], fill="white")
    if not corrupt_leaf_box:
        draw.rectangle([140 * scale, 220 * scale, 170 * scale, 260 * scale], fill="white")
    if stray_outside:
        draw.rectangle([30 * scale, 40 * scale, 170 * scale, 100 * scale], fill="black")
    img.save(path)


def _snapshot_files(root):
    return sorted((str(p.relative_to(root)), p.read_bytes()) for p in root.rglob("*") if p.is_file())


def test_prepare_handoff_is_read_only_exposes_template_mask_scale_and_outbound_disclosure(tmp_path):
    proj = _setup_project(tmp_path)
    before_files = _snapshot_files(proj)

    ext = desktop_worker.dispatch(
        {
            "operation": "prepare_ai_retouch_handoff",
            "path": str(proj),
            "panel": 1,
            "zone_mm": [20.0, 130.0, 80.0, 40.0],
            "preserved_zones": [[90.0, 130.0, 20.0, 40.0]],
            "provider": "chatgpt_image",
            "prompt": "Aérer la zone gauche",
        }
    )
    assert ext["purpose"] == "ai_retouch_handoff_preview"
    assert ext["template_svg"].startswith("<svg ") and 'fill="black"' in ext["template_svg"]
    assert ext["mask_svg"].startswith("<svg ") and 'fill="white"' in ext["mask_svg"]
    assert ext["allowed_area_mm2"] == pytest.approx(70.0 * 40.0)
    assert ext["scale"]["width_mm"] == 200.0
    assert ext["scale"]["height_mm"] == 300.0
    assert ext["scale"]["recommended_pixels"][0] > 0
    assert ext["outbound_disclosure"]["automatic_upload"] is False
    assert ext["outbound_disclosure"]["mode"] == "external_manual"
    assert len(ext["outbound_disclosure"]["would_leave_machine"]) >= 2
    assert len(ext["outbound_disclosure"]["stays_local"]) >= 3

    local = ai_retouch.prepare_ai_retouch_handoff(
        proj, 1, [20.0, 130.0, 80.0, 40.0], provider="comfyui", prompt="Local"
    )
    assert local["outbound_disclosure"]["automatic_upload"] is False
    assert local["outbound_disclosure"]["mode"] == "local_manual"
    assert local["outbound_disclosure"]["would_leave_machine"] == []

    # Strictly read-only on disk.
    assert _snapshot_files(proj) == before_files


def test_archive_sha256_is_verified_on_reopen_and_detects_tampering_or_deletion(tmp_path):
    proj = _setup_project(tmp_path)
    retouch_png = tmp_path / "retouch.png"
    _draw_retouched_png(retouch_png, widen_bridge=True, stray_outside=True, corrupt_leaf_box=True)

    prop = ai_retouch.propose_ai_retouch(
        proj,
        1,
        retouch_png,
        [20.0, 130.0, 80.0, 40.0],
        provider="chatgpt_image",
        prompt="Changer le rythme gauche",
    )
    archive_info = prop["retouch_archive"]
    assert archive_info["template_svg"].startswith("<svg ")
    assert archive_info["mask_svg"].startswith("<svg ")
    assert archive_info["scale"]["actual_pixels"] == [800, 1200]
    assert (proj / "proposals" / prop["id"] / "ai-retouch" / "template.svg").is_file()
    assert (proj / "proposals" / prop["id"] / "ai-retouch" / "mask.svg").is_file()

    corrections.apply(proj, prop["id"])

    # Reopening verifies SHA-256 digests cleanly.
    opened = desktop_worker.dispatch({"operation": "open_project", "path": str(proj)})
    archives = opened["ai_retouch_archives"]
    assert len(archives) == 1
    assert archives[0]["proposal_id"] == prop["id"]
    assert archives[0]["status"] == "verified"
    assert archives[0]["is_active"] is True
    assert archives[0]["source_sha256"] == archive_info["source_sha256"]

    # Tampering with the archived image is detected on reopen without crashing project open.
    archived_src = proj / "proposals" / prop["id"] / "ai-retouch" / "source.png"
    archived_src.write_bytes(archived_src.read_bytes() + b"tampered")
    opened_tampered = projects.snapshot(proj)
    assert opened_tampered["ai_retouch_archives"][0]["status"] == "mismatch"
    assert "SHA-256" in opened_tampered["ai_retouch_archives"][0]["detail"]

    # Removing the archive directory is detected as missing on reopen.
    shutil.rmtree(proj / "proposals" / prop["id"] / "ai-retouch")
    opened_missing = projects.snapshot(proj)
    assert opened_missing["ai_retouch_archives"][0]["status"] == "missing"


def test_inverted_aspect_empty_and_tangent_failures_preserve_project_and_guide_recovery(tmp_path):
    proj = _setup_project(tmp_path)
    before_files = _snapshot_files(proj)

    # 1. Inverted image -> ai_retouch_inverted; flipping black_is_metal=False recovers cleanly!
    normal_png = tmp_path / "normal.png"
    _draw_retouched_png(normal_png, widen_bridge=True, stray_outside=False, corrupt_leaf_box=False)
    inverted_png = tmp_path / "inverted.png"
    with Image.open(normal_png) as img:
        ImageOps.invert(img.convert("RGB")).save(inverted_png)

    with pytest.raises(InputError) as exc_inv:
        ai_retouch.propose_ai_retouch(proj, 1, inverted_png, [20.0, 130.0, 80.0, 40.0], black_is_metal=True)
    assert exc_inv.value.code == "ai_retouch_inverted"
    assert _snapshot_files(proj) == before_files

    # 2. Wrong aspect ratio -> ai_retouch_aspect.
    wrong_aspect = tmp_path / "wide.png"
    Image.new("RGB", (600, 200), "black").save(wrong_aspect)
    with pytest.raises(InputError) as exc_aspect:
        ai_retouch.propose_ai_retouch(proj, 1, wrong_aspect, [20.0, 130.0, 80.0, 40.0])
    assert exc_aspect.value.code == "ai_retouch_aspect"
    assert _snapshot_files(proj) == before_files

    # 3. Empty / all-white image (no metal after binarization) -> ai_retouch_empty.
    blank = tmp_path / "blank.png"
    Image.new("RGB", (400, 600), "white").save(blank)
    with pytest.raises(InputError) as exc_empty:
        ai_retouch.propose_ai_retouch(proj, 1, blank, [20.0, 130.0, 80.0, 40.0])
    assert exc_empty.value.code == "ai_retouch_empty"
    assert _snapshot_files(proj) == before_files

    # 4. No-op retouch (exact unchanged SVG inside mask) -> ai_retouch_empty.
    noop_svg = tmp_path / "motif.svg"
    with pytest.raises(InputError) as exc_noop:
        ai_retouch.propose_ai_retouch(proj, 1, noop_svg, [20.0, 130.0, 80.0, 40.0])
    assert exc_noop.value.code == "ai_retouch_empty"
    assert _snapshot_files(proj) == before_files

    # 5. Tangent seam contact outside mask edge -> ai_retouch_tangent_seam.
    tangent_svg = tmp_path / "tangent.svg"
    tangent_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300">'
        '<path fill-rule="evenodd" d="M0 0H200V300H0Z M60 100H140V200H60Z M140 200H180V260H140Z"/></svg>',
        encoding="utf8",
    )
    with pytest.raises(InputError) as exc_tangent:
        ai_retouch.propose_ai_retouch(proj, 1, tangent_svg, [10.0, 10.0, 180.0, 280.0])
    assert exc_tangent.value.code == "ai_retouch_tangent_seam"
    assert _snapshot_files(proj) == before_files

    # Targeted recovery on inverted image: toggling black_is_metal=False succeeds!
    recovered = ai_retouch.propose_ai_retouch(
        proj, 1, inverted_png, [20.0, 130.0, 80.0, 40.0], black_is_metal=False
    )
    assert recovered["parameters"]["black_is_metal"] is False
    assert recovered["retouch_archive"]["scale"]["polarity"] == "white_is_metal"
