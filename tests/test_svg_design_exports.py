"""SVG as exported by design tools: interpreted exactly, or refused with a reason."""
import math

import pytest
from shapely.geometry import Polygon, box

from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg
from oxypanel.svg_normalization import normalize

PLATE = box(10, 10, 90, 190)


def svg(tmp_path, body, viewbox="0 0 100 200"):
    path = tmp_path/"source.svg"
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                    f'viewBox="{viewbox}">{body}</svg>')
    return path


@pytest.mark.parametrize("body", [
    '<style>.st0{fill:#1D1D1B;}</style><path class="st0" d="M10 10H90V190H10Z"/>',
    '<style>/* Illustrator */ .a, .b { fill: #231F20 } .b{stroke-miterlimit:10}</style><rect class="b" x="10" y="10" width="80" height="180"/>',
    '<path fill="#1d1d1b" d="M10 10H90V190H10Z"/>',
    '<path fill="rgb(10%,10%,10%)" d="M10 10H90V190H10Z"/>',
    '<path fill="currentColor" d="M10 10H90V190H10Z"/>',
    '<g color="#000"><path fill="currentColor" d="M10 10H90V190H10Z"/></g>',
    '<path fill="black" opacity="100%" d="M10 10H90V190H10Z"/>',
    '<path fill="black" stroke="black" stroke-width="0.1px" d="M10 10H90V190H10Z"/>',
    '<path fill="black" stroke="black" stroke-width="3" stroke-opacity="0" d="M10 10H90V190H10Z"/>',
    '<defs><rect id="p" width="80" height="180"/></defs><use href="#p" x="10" y="10"/>',
    '<defs><rect id="p" width="80" height="180"/></defs><use xlink:href="#p" transform="translate(10 10)"/>',
    '<sodipodi:namedview xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"/><path d="M10 10H90V190H10Z"/>',
])
def test_design_tool_exports_are_read_exactly(tmp_path, body):
    geometry = read_svg(svg(tmp_path, body), 100, 200)
    assert geometry.symmetric_difference(PLATE).area < 1e-6


def test_class_rules_sit_between_attributes_and_inline_style(tmp_path):
    body = ('<style>.cut{fill:white}</style><rect width="100" height="200"/>'
            '<rect class="cut" fill="black" x="10" y="10" width="10" height="10"/>'
            '<rect class="cut" style="fill:black" x="40" y="10" width="10" height="10"/>')
    geometry = read_svg(svg(tmp_path, body), 100, 200)
    assert geometry.area == pytest.approx(100*200 - 100)


def test_rounded_rectangle_follows_svg_radius_rules(tmp_path):
    exact = 80*180 - (4 - math.pi)*5**2
    for radii in ('rx="5"', 'ry="5"', 'rx="5" ry="5"'):
        geometry = read_svg(svg(tmp_path, f'<rect x="10" y="10" width="80" height="180" {radii}/>'), 100, 200, .01)
        assert geometry.area == pytest.approx(exact, abs=0.5)
        assert geometry.bounds == pytest.approx((10, 10, 90, 190))
    # Radii larger than half a side are clamped, not refused: ry inherits rx = 100
    # before clamping, so the corners are 40 × 90 quarter ellipses.
    clamped = read_svg(svg(tmp_path, '<rect x="10" y="10" width="80" height="180" rx="100"/>'), 100, 200, .01)
    assert clamped.area == pytest.approx(80*180 - (4 - math.pi)*40*90, abs=2)


def test_used_definition_draws_once_per_reference(tmp_path):
    body = ('<rect width="100" height="200"/><defs><circle id="hole" r="5" fill="white"/></defs>'
            '<use href="#hole" x="30" y="30"/><use href="#hole" x="70" y="170"/>')
    geometry = read_svg(svg(tmp_path, body), 100, 200, .01)
    assert len(geometry.interiors) == 2
    assert geometry.area == pytest.approx(20000 - 2*math.pi*25, abs=0.5)


@pytest.mark.parametrize("body,reason", [
    ('<style>path{fill:black}</style><path d="M10 10H90V190H10Z"/>', 'Sélecteur'),
    ('<style>@media print{.a{fill:black}}</style><path d="M10 10H90V190H10Z"/>', 'Feuille|Sélecteur'),
    ('<style>.a{fill:black;mix-blend-mode:multiply}</style><path class="a" d="M10 10H90V190H10Z"/>', 'Style'),
    ('<path fill="#808080" d="M10 10H90V190H10Z"/>', 'non binaire'),
    ('<path fill="#123456" d="M10 10H90V190H10Z"/>', 'non binaire'),
    ('<path fill="red" d="M10 10H90V190H10Z"/>', 'non binaire'),
    ('<path fill="black" opacity="50%" d="M10 10H90V190H10Z"/>', 'Transparence'),
    ('<path fill="black" opacity="moitié" d="M10 10H90V190H10Z"/>', 'Opacité'),
    ('<path fill="black" stroke="black" stroke-width="2" d="M10 10H90V190H10Z"/>', 'traits'),
    ('<use href="#absent"/>', 'Référence'),
    ('<use href="other.svg#p"/>', 'Référence'),
    ('<g id="loop"><use href="#loop"/></g>', 'circulaires'),
    ('<defs><script>alert(1)</script></defs><rect width="10" height="10"/>', 'script'),
    ('<defs><text id="t">A</text></defs><use href="#t"/>', 'text'),
])
def test_unreproducible_exports_are_refused_with_a_reason(tmp_path, body, reason):
    with pytest.raises(InputError, match=reason):
        read_svg(svg(tmp_path, body), 100, 200)


def test_normalization_keeps_definitions_used_by_reference(tmp_path):
    source = tmp_path/'source.svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="20cm" height="10cm" viewBox="0 0 200 100">'
                      '<style>.m{fill:#1d1d1b}</style><defs><rect id="r" width="200" height="100"/></defs>'
                      '<use class="m" href="#r"/></svg>')
    receipt = normalize(source, tmp_path/'normalized.svg', Settings(panel_width_mm=200, panel_height_mm=100))
    assert receipt['removed_unused_defs'] == 0
    assert read_svg(tmp_path/'normalized.svg', 200, 100).equals(box(0, 0, 200, 100))


def test_without_viewbox_physical_sizes_use_css_pixels_like_the_normalizer(tmp_path):
    # width="100mm" spans 377.95 user units: a 50 px circle is a 26.46 mm hole.
    path = tmp_path / "px.svg"
    path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="200mm">'
                    '<rect width="377.95" height="755.9"/><circle cx="188.98" cy="377.95" r="50" fill="white"/></svg>')
    geometry = read_svg(path, 100, 200, .01)
    hole = Polygon(geometry.interiors[0])
    assert hole.bounds[2] - hole.bounds[0] == pytest.approx(100 * 25.4 / 96, abs=0.05)


@pytest.mark.parametrize("text,reason", [
    ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><rect width="100"', 'XML mal formé'),
    ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 200"><defs><rect id="a" width="9" height="9"/></defs>'
     '<use href="#a" x=""/></svg>', 'Attribut SVG invalide'),
])
def test_unreadable_files_are_refused_as_input_not_as_internal_errors(tmp_path, text, reason):
    path = tmp_path / "bad.svg"
    path.write_text(text)
    with pytest.raises(InputError, match=reason):
        read_svg(path, 100, 200)


def test_strokes_are_judged_on_drawn_shapes_and_accept_absolute_units(tmp_path):
    grouped = svg(tmp_path, '<g stroke="#000" stroke-width="2"><path stroke="none" d="M10 10H90V190H10Z"/></g>')
    assert read_svg(grouped, 100, 200).symmetric_difference(PLATE).area < 1e-6
    # CSS mm are 96/25.4 user units: here 0.03mm is 0.11 user unit, so 0.11 mm on the plate.
    hairline = svg(tmp_path, '<path stroke="black" stroke-width="0.03mm" d="M10 10H90V190H10Z"/>')
    assert read_svg(hairline, 100, 200).symmetric_difference(PLATE).area < 1e-6
    thick = svg(tmp_path, '<path stroke="black" stroke-width="0.1mm" d="M10 10H90V190H10Z"/>')
    with pytest.raises(InputError, match='traits'):
        read_svg(thick, 100, 200)
