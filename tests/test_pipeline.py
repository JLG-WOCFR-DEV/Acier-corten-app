import json
import ezdxf
import pytest
from shapely.geometry import box, Point
from oxypanel.model import Settings, InputError
from oxypanel.geometry import analyze, split_panels
from oxypanel.svg import read_svg, write_svg
from oxypanel.dxf import read_dxf, write_dxf, compare
from oxypanel.cli import process


def svg(tmp_path, body, viewbox="0 0 100 200"):
    path = tmp_path / "source.svg"
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}">{body}</svg>')
    return path


def test_mass_is_analytic_not_density_in_mm():
    report = analyze(box(0, 0, 900, 1800), Settings())
    assert report["metrics"]["mass_kg"] == pytest.approx(38.151)
    assert report["mechanical_status"] == "not_evaluated"
    assert "unconfirmed" in report["manufacturing_status"]


def test_hole_changes_mass_and_cut_length():
    g = box(0, 0, 100, 200).difference(box(20, 20, 80, 180))
    r = analyze(g, Settings(panel_width_mm=100, panel_height_mm=200))
    assert r["metrics"]["metal_area_mm2"] == 10400
    assert r["metrics"]["cut_length_mm"] == 1040
    assert r["metrics"]["holes"] == 1


def test_detached_island_is_error():
    g = box(0, 0, 100, 200).difference(box(10, 10, 90, 190)).union(box(40, 80, 60, 120))
    r = analyze(g, Settings(panel_width_mm=100, panel_height_mm=200))
    assert r["geometry_status"] == "rejected"
    assert any(f["code"] == "DISCONNECTED_METAL" for f in r["findings"])


def test_internal_narrow_bridge_detected_by_erosion():
    g = box(0, 0, 100, 90).union(box(0, 110, 100, 200)).union(box(49, 90, 51, 110))
    r = analyze(g, Settings(panel_width_mm=100, panel_height_mm=200))
    assert any(f["code"] == "EROSION_DISCONNECTION" for f in r["findings"])


def test_white_over_black_is_cutout(tmp_path):
    source = svg(tmp_path, '<rect width="100" height="200"/><rect x="20" y="20" width="60" height="160" fill="white"/>')
    g = read_svg(source, 100, 200)
    assert g.area == 10400
    assert len(g.interiors) == 1


@pytest.mark.parametrize("rule,area", [("evenodd", 10400), ("nonzero", 20000)])
def test_fill_rule_changes_nested_rings(tmp_path, rule, area):
    source = svg(tmp_path, f'<path fill-rule="{rule}" d="M0 0L100 0L100 200L0 200Z M20 20L80 20L80 180L20 180Z"/>')
    assert read_svg(source, 100, 200).area == area


def test_group_transform_scale_and_hole(tmp_path):
    source = svg(
        tmp_path,
        '<rect width="100" height="200"/><g transform="translate(20,40) scale(2)"><rect width="20" height="40" fill="white"/></g>',
    )
    g = read_svg(source, 100, 200)
    assert g.area == 16800
    assert not g.contains(Point(30, 50))


def test_cubic_curve_retained_with_bounded_error(tmp_path):
    source = svg(tmp_path, '<path d="M10 10 C90 10 90 190 10 190 Z"/>')
    a = read_svg(source, 100, 200, 0.1)
    b = read_svg(source, 100, 200, 0.01)
    assert a.boundary.hausdorff_distance(b.boundary) < 0.11


@pytest.mark.parametrize(
    "body",
    [
        '<path d="M0 0L100 0L100 200"/>',
        '<path d="M0 0L100 200L0 200L100 0Z"/>',
        '<rect width="100" height="200" fill="red"/>',
        '<rect width="100" height="200" stroke="black"/>',
        '<image href="x.png"/>',
        "<text>Bonjour</text>",
        "<style>path{fill:red}</style>",
        '<rect width="100" height="200" opacity="0.5"/>',
        '<rect width="100" height="200" clip-path="url(#x)"/>',
        '<rect width="100" height="200" transform="scale(0)"/>',
    ],
)
def test_unsupported_svg_refuses_silent_conversion(tmp_path, body):
    with pytest.raises(InputError):
        read_svg(svg(tmp_path, body), 100, 200)


def test_aspect_ratio_cannot_silently_stretch(tmp_path):
    with pytest.raises(InputError, match="Rapport"):
        read_svg(svg(tmp_path, '<rect width="100" height="200"/>'), 100, 100)


def test_dxf_roundtrip_preserves_asymmetric_holes_and_units(tmp_path):
    g = box(0, 0, 100, 200).difference(box(10, 20, 30, 60))
    p = tmp_path / "panel.dxf"
    write_dxf(p, g, 200)
    physical = ezdxf.readfile(p)
    assert physical.units == 4
    assert physical.modelspace().query("LWPOLYLINE")[1].closed
    assert compare(g, read_dxf(p, 200), 0.1)["passed"]


@pytest.mark.parametrize("defect", ["units", "open", "duplicate", "crossing", "line", "elevation"])
def test_bad_dxf_rejected(tmp_path, defect):
    d = ezdxf.new("R2010")
    d.units = 4
    pts = [(0, 0), (100, 0), (100, 200), (0, 200)]
    e = d.modelspace().add_lwpolyline(pts, close=defect != "open")
    if defect == "units":
        d.units = 1
    if defect == "duplicate":
        d.modelspace().add_lwpolyline(list(reversed(pts)), close=True)
    if defect == "crossing":
        d.modelspace().add_lwpolyline([(50, 50), (150, 50), (150, 150), (50, 150)], close=True)
    if defect == "line":
        d.modelspace().add_line((0, 0), (1, 1))
    if defect == "elevation":
        e.dxf.elevation = 3
    p = tmp_path / "bad.dxf"
    d.saveas(p)
    with pytest.raises(InputError):
        read_dxf(p, 200)


def test_export_comparison_detects_lost_hole():
    a = box(0, 0, 100, 200).difference(box(20, 20, 40, 40))
    assert not compare(a, box(0, 0, 100, 200), 0.1)["passed"]


def test_triptych_gap_removes_material_and_panel_origins_reset():
    settings = Settings(panel_width_mm=100, panel_height_mm=200, panels=3, gap_mm=20)
    parts = split_panels(box(0, 0, 340, 200), settings)
    assert len(parts) == 3
    assert all(p.bounds == (0, 0, 100, 200) for p in parts)
    assert sum(p.area for p in parts) == 60000


def test_full_report_has_hashes_and_never_mechanical_approval(tmp_path):
    source = svg(tmp_path, '<rect width="100" height="200"/>')
    out = tmp_path / "report"
    r = process(source, out, Settings(panel_width_mm=100, panel_height_mm=200))
    assert r["panels"][0]["dxf_roundtrip"]["passed"]
    assert len(r["panels"][0]["dxf_sha256"]) == 64
    assert r["mechanical_status"] == "not_evaluated"
    assert (out / "report.html").is_file()
    with pytest.raises(InputError, match="vide"):
        process(source, out, Settings())


def test_island_does_not_receive_dxf(tmp_path):
    source = svg(
        tmp_path,
        '<rect width="100" height="200"/><rect x="10" y="10" width="80" height="180" fill="white"/><rect x="40" y="80" width="20" height="40"/>',
    )
    out = tmp_path / "out"
    r = process(source, out, Settings(panel_width_mm=100, panel_height_mm=200))
    assert r["panels"][0]["geometry_status"] == "rejected"
    assert not list(out.glob("*.dxf"))


@pytest.mark.parametrize(
    "kwargs", [{"panels": 4}, {"thickness_mm": -1}, {"gap_mm": -1}, {"panel_width_mm": float("nan")}]
)
def test_invalid_physical_inputs(kwargs):
    with pytest.raises(InputError):
        Settings(**kwargs)


def test_normalized_svg_roundtrip(tmp_path):
    g = box(0, 0, 100, 200).difference(box(10, 20, 30, 60))
    p = tmp_path / "round.svg"
    write_svg(p, g, 100, 200)
    assert read_svg(p, 100, 200).equals(g)


def test_png_pipeline_has_correct_polarity_and_keeps_hole(tmp_path):
    from PIL import Image, ImageDraw

    source = tmp_path / "source.png"
    im = Image.new("RGB", (100, 200), "black")
    ImageDraw.Draw(im).rectangle((20, 40, 79, 159), fill="white")
    im.save(source)
    r = process(source, tmp_path / "out", Settings(panel_width_mm=100, panel_height_mm=200))
    metrics = r["panels"][0]["metrics"]
    assert metrics["metal_components"] == 1
    assert metrics["holes"] == 1
    assert metrics["metal_area_mm2"] == pytest.approx(12800, abs=50)
    assert r["panels"][0]["dxf_roundtrip"]["passed"]


@pytest.mark.mesh
def test_native_mesh_preserves_plate_and_supports(tmp_path):
    """Exercise the real Gmsh binding, including the Linux ARM system fallback."""
    import subprocess
    import sys

    source = tmp_path / "plate.wkt"
    source.write_text(box(0, 0, 30, 300).wkt)
    out = tmp_path / "mesh"
    subprocess.run(
        [sys.executable, "-m", "oxypanel.mesh_worker", str(source), str(out), "--size", "15", "--height", "300"],
        check=True,
        timeout=30,
    )
    mesh = json.loads((out / "mesh.json").read_text())
    assert mesh["quality"]["passed_basic_checks"]
    assert mesh["quality"]["mesh_area_mm2"] == pytest.approx(9000)
    assert mesh["fixed_bottom_nodes"]
    assert all(abs(mesh["nodes"][str(n)][1]) < 1e-7 for n in mesh["fixed_bottom_nodes"])
