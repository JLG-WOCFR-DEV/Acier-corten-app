from copy import deepcopy
from dataclasses import asdict
import uuid

from PIL import Image, ImageDraw
import pytest
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from oxypanel import projects, settings_drafts, corrections
from oxypanel.model import InputError, Settings
from oxypanel.raster_cleanup import clean, guard, validate
from oxypanel.project_backup import backup_project, restore_project
from oxypanel.svg import read_svg


def options(**values):
    return {"threshold": 128, "invert": False, **values}


@pytest.mark.parametrize("key,value", [
    ("dust_area_mm2", -1), ("dust_area_mm2", 101), ("smoothing_mm", .151),
    ("simplify_mm", float("nan")), ("simplify_mm", True), ("smoothing_mm", None),
    ("threshold", 1.5), ("threshold", 255), ("invert", 0), ("unexpected", 1),
])
def test_bounds_types_and_unknown_fields(key, value):
    with pytest.raises(InputError):
        validate(options(**{key: value}))


def test_physical_dust_keeps_small_holes_and_reports_only_removed_islands():
    main = box(0, 0, 20, 20).difference(box(2, 2, 2.1, 2.1))
    original = unary_union([main, box(22, 2, 22.5, 2.5), box(25, 2, 27, 4)])
    changed, receipt = clean(original, options(dust_area_mm2=1), Settings())
    assert receipt["before"]["components"] == 3 and receipt["after"]["components"] == 2
    assert receipt["before"]["holes"] == receipt["after"]["holes"] == 1
    assert receipt["stages"][0]["removed_area_mm2"] == pytest.approx(.25)
    assert original.difference(changed).area == pytest.approx(.25)
    # A threshold exactly equal to the island's area keeps it.
    same, _ = clean(original, options(dust_area_mm2=.25), Settings())
    assert same.equals(original)


def test_smoothing_and_simplification_have_measured_bounded_effects():
    main = box(0, 0, 20, 20).difference(box(5, 5, 15, 15))
    smoothed, receipt = clean(main, options(smoothing_mm=.05), Settings())
    assert not smoothed.equals(main)
    assert smoothed.bounds == main.bounds
    assert receipt["after"]["holes"] == 1
    assert 0 < receipt["difference_area_mm2_after_dust"] <= main.area * .001
    assert receipt["boundary_deviation_mm"] <= .05 + 1e-8
    jagged = box(0, 0, 20, 20).difference(Polygon([(5, 5), (10, 5.001), (15, 5), (15, 15), (5, 15)]))
    simplified, receipt = clean(jagged, options(simplify_mm=.01), Settings())
    assert not simplified.equals(jagged)
    assert receipt["after"]["vertices"] < receipt["before"]["vertices"]
    assert receipt["boundary_deviation_mm"] <= .01


def test_tiny_holes_and_changed_border_are_refused_instead_of_hidden():
    geometry = box(0, 0, 20, 20).difference(box(8, 8, 8.01, 8.01))
    with pytest.raises(InputError) as error:
        clean(geometry, options(smoothing_mm=.05), Settings())
    assert error.value.code == "raster_cleanup_topology"
    with pytest.raises(InputError) as error:
        guard(box(0, 0, 10, 10), box(.001, 0, 10, 10), .05, box(0, 0, 10, 10))
    assert error.value.code == "raster_cleanup_bounds"


def test_combined_budget_is_relative_to_the_post_dust_geometry():
    geometry = box(0, 0, 20, 20)
    candidate = geometry.difference(box(5, 5, 6, 6))
    with pytest.raises(InputError):
        guard(geometry, candidate, .15, geometry)
    with pytest.raises(InputError) as error:
        clean(geometry, options(smoothing_mm=.03), Settings(tolerance_mm=.02))
    assert error.value.code == "raster_cleanup_deviation"


def picture(path, resolution=1, invert=False):
    image = Image.new("RGB", (200 * resolution, 100 * resolution), "black" if invert else "white")
    draw = ImageDraw.Draw(image)
    for x, y, width, height, metal in [
        (0, 0, 180, 100, True), (10, 10, 30, 20, False), (70, 40, 2, 2, False),
        (190, 10, 1, 1, True), (190, 20, 3, 3, True),
    ]:
        fill = ("white" if metal else "black") if invert else ("black" if metal else "white")
        draw.rectangle((x * resolution, y * resolution, (x + width) * resolution - 1,
                        (y + height) * resolution - 1), fill=fill)
    image.save(path)


def configure(root, snapshot, raster, settings=None):
    p = snapshot["project"]
    return projects.configure(root, settings or p["settings"], p["mechanical"], raster)


@pytest.mark.parametrize("invert", [False, True])
def test_two_resolutions_same_mm_small_holes_borders_and_reversible_project(tmp_path, invert):
    candidates = []
    receipts = []
    for resolution in (1, 2):
        source = tmp_path / f"source-{resolution}.png"
        picture(source, resolution, invert)
        source_bytes = source.read_bytes()
        root = tmp_path / f"project-{resolution}"
        created = projects.new_project(root, source)
        configured = configure(root, created, options(invert=invert),
                               asdict(Settings(panel_width_mm=200, panel_height_mm=100)))
        baseline = projects.analyze_project(root)
        _, base_folder, _ = projects.active(*projects.load(root))
        original = read_svg(base_folder / "source-candidate.svg", 200, 100, .001)
        configured = configure(root, baseline, options(invert=invert, dust_area_mm2=2, smoothing_mm=.02, simplify_mm=.01))
        assert configured["source_import"]["state"] == "stale"
        current = projects.analyze_project(root)
        assert current["source_import"]["state"] == "current"
        contract = current["source_import"]["contract"]
        receipts.append(contract["cleanup"])
        _, folder, report = projects.active(*projects.load(root))
        assert report["raster_cleanup"] == contract["cleanup"]
        candidates.append(read_svg(folder / "source-candidate.svg", 200, 100, .001))
        assert contract["cleanup"]["after"]["components"] == 2
        assert contract["cleanup"]["after"]["holes"] == 2
        assert contract["cleanup"]["stages"][0]["removed_area_mm2"] == pytest.approx(1)
        assert candidates[-1].bounds == original.bounds
        assert report["panels"][0]["geometry_status"] == 'rejected'
        assert 'dxf_roundtrip' not in report["panels"][0]  # The 9 mm² detached island remains a finding.
        assert source.read_bytes() == source_bytes == (root / current["project"]["source"]["path"]).read_bytes()
        archive = backup_project(root, tmp_path / f"backup-{resolution}.zip")
        restored = restore_project(archive["archive"], tmp_path / f"restored-{resolution}")
        assert projects.snapshot(restored["directory"])["source_import"] == current["source_import"]
        configure(root, current, options(invert=invert))
        reset = projects.analyze_project(root)
        _, folder, _ = projects.active(*projects.load(root))
        assert read_svg(folder / "source-candidate.svg", 200, 100, .001).equals(original)
        assert reset["source_import"]["contract"]["cleanup"]["after"] == baseline["source_import"]["contract"]["cleanup"]["after"]
    assert candidates[0].boundary.hausdorff_distance(candidates[1].boundary) <= .15
    assert candidates[0].symmetric_difference(candidates[1]).area <= candidates[0].area * .001
    assert receipts[0]["after"]["components"] == receipts[1]["after"]["components"]
    assert receipts[0]["after"]["holes"] == receipts[1]["after"]["holes"]


def test_all_dust_removed_allows_real_dxf_roundtrip(tmp_path):
    source = tmp_path / 'source.png'
    picture(source)
    root = tmp_path / 'project'
    current = projects.new_project(root, source)
    configure(root, current, options(dust_area_mm2=10, smoothing_mm=.02, simplify_mm=.01),
              asdict(Settings(panel_width_mm=200, panel_height_mm=100)))
    current = projects.analyze_project(root)
    _, _, report = projects.active(*projects.load(root))
    assert report['panels'][0]['dxf_roundtrip']['passed']
    assert current['source_import']['contract']['cleanup']['stages'][0]['removed_area_mm2'] == 10


def test_optional_incomplete_cleanup_draft_and_old_shape_are_recoverable(tmp_path):
    source = tmp_path / "source.png"
    picture(source)
    root = tmp_path / "project"
    snapshot = projects.new_project(root, source)
    draft = deepcopy(settings_drafts.values(snapshot["project"]))
    draft["raster"]["smoothing_mm"] = None
    settings_drafts.save_draft(root, str(uuid.uuid4()), 1, snapshot["settings_base_sha256"], draft)
    assert projects.snapshot(root)["settings_drafts"][0]["values"]["raster"]["smoothing_mm"] is None
    updated = configure(root, snapshot, options(smoothing_mm=.01))
    old = deepcopy(settings_drafts.values(updated["project"]))
    old["raster"].pop("smoothing_mm")
    settings_drafts.save_draft(root, str(uuid.uuid4()), 1, updated["settings_base_sha256"], old)
    assert any(d["values"] == old for d in projects.snapshot(root)["settings_drafts"])


def test_corrected_svg_skips_cleanup_and_undo_replays_it_once(tmp_path):
    source = tmp_path / "source.png"
    picture(source)
    root = tmp_path / "project"
    created = projects.new_project(root, source)
    configure(root, created, options(dust_area_mm2=2), asdict(Settings(panel_width_mm=200, panel_height_mm=100)))
    baseline = projects.analyze_project(root)
    proposal = corrections.propose(root, 1, 'remove_hole', {'center': [20, 20]})
    changed = corrections.apply(root, proposal['id'])
    assert changed['input_metadata']['format'] == 'svg'
    assert 'cleanup' not in changed['source_import']['contract']
    # Corrections keep the configured raster controls as historical context, without replaying on SVG.
    undone = corrections.history(root, -1)
    assert undone['source_import']['contract']['cleanup']['after'] == baseline['source_import']['contract']['cleanup']['after']
