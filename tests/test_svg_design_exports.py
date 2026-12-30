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


SHEET = '<style>.metal{fill:black}.cut{fill:white}</style>'


@pytest.mark.parametrize("body", [
    # Between classes, the order of the sheet decides, not the order of the words in the attribute.
    SHEET + '<rect class="metal" width="100" height="200"/><rect class="metal cut" x="10" y="10" width="20" height="20"/>',
    SHEET + '<rect class="metal" width="100" height="200"/><rect class="cut metal" x="10" y="10" width="20" height="20"/>',
    # Property by property, across several sheets, a later rule for the same class counted at its own place.
    '<style>.cut{fill:white;fill-rule:evenodd}.metal{fill:black}</style><style>.cut{fill:white}</style>'
    '<rect width="100" height="200"/><rect class="cut metal" x="10" y="10" width="20" height="20"/>',
])
def test_the_last_rule_of_the_sheet_wins_between_classes(tmp_path, body):
    geometry = read_svg(svg(tmp_path, body), 100, 200)
    assert geometry.equals(box(0, 0, 100, 200).difference(box(10, 10, 30, 30)))


def test_important_declarations_are_refused_rather_than_misread(tmp_path):
    for body in ('<style>.a{visibility:hidden!important}</style><rect class="a" width="100" height="200"/>',
                 '<rect style="display:none !important" width="100" height="200"/>'):
        with pytest.raises(InputError, match="!important"):
            read_svg(svg(tmp_path, body), 100, 200)


CUT = '<rect fill="white" {} x="10" y="10" width="20" height="20"/>'


@pytest.mark.parametrize("group,cut", [
    ('<g visibility="hidden">{}</g>', 'visibility="visible"'),
    ('<g style="visibility:hidden"><g>{}</g></g>', 'style="visibility:visible"'),
    ('<style>.off{{visibility:hidden}}.on{{visibility:visible}}</style><g class="off">{}</g>', 'class="on"'),
    ('<g visibility="collapse"><text>hors dessin</text>{}</g>', 'visibility="visible"'),
    ('<defs><g id="c">{}</g></defs><use href="#c" visibility="hidden"/>', 'visibility="visible"'),
    ('<g visibility="hidden"><g visibility="visible"><g visibility="inherit">{}</g></g></g>', ''),
])
def test_a_visible_shape_is_drawn_inside_a_hidden_group(tmp_path, group, cut):
    body = '<rect width="100" height="200"/>' + group.format(CUT.format(cut))
    geometry = read_svg(svg(tmp_path, body), 100, 200)
    assert geometry.equals(box(0, 0, 100, 200).difference(box(10, 10, 30, 30)))


@pytest.mark.parametrize("hidden", [
    '<g visibility="hidden">{}</g>',
    '<g visibility="hidden"><g visibility="visible" display="none">{}</g></g>',
    '<g visibility="hidden">{}<defs><rect visibility="visible" width="9" height="9"/></defs></g>',
    '<g display="none"><g visibility="visible">{}</g></g>',
    # What stays hidden is not checked: these would be refused if drawn.
    '<g visibility="hidden" opacity=".5"><text>note</text><path fill="red" d="M0 0H9V9Z"/>'
    '<g style="font-size:3px">{}</g><use href="#absent"/></g>',
    '<g id="loop" visibility="hidden">{}<use href="#loop"/></g>',
])
def test_what_stays_hidden_is_neither_drawn_nor_checked(tmp_path, hidden):
    body = '<rect width="100" height="200"/>' + hidden.format(CUT.format(''))
    assert read_svg(svg(tmp_path, body), 100, 200).equals(box(0, 0, 100, 200))


def test_shown_content_of_a_hidden_group_keeps_every_check(tmp_path):
    for content, reason in (('<text><tspan visibility="visible">1</tspan></text>', 'text'),
                            ('<path visibility="visible" fill="red" d="M0 0H9V9Z"/>', 'non binaire'),
                            ('<path visibility="sometimes" d="M0 0H9V9Z"/>', 'Visibilité')):
        with pytest.raises(InputError, match=reason):
            read_svg(svg(tmp_path, f'<rect width="100" height="200"/><g visibility="hidden">{content}</g>'), 100, 200)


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


@pytest.mark.parametrize('fill,area', [('black', 84*184), ('none', 84*184 - 76*176)])
def test_thick_stroke_becomes_metal_with_analytic_area(tmp_path, fill, area):
    source = svg(tmp_path, f'<path fill="{fill}" stroke="black" stroke-width="4" d="M10 10H90V190H10Z"/>')
    geometry, report = read_svg(source, 100, 200, strokes='metal', return_report=True)
    assert geometry.area == pytest.approx(area)
    assert geometry.bounds == (8, 8, 92, 192)
    assert report == {'strokes_converted': 1, 'strokes_ignored': 0, 'symbols_resolved': 0}
    for options in ({}, {'strokes': 'refuse'}):
        with pytest.raises(InputError, match='traits'):
            read_svg(source, 100, 200, **options)


def test_ignored_strokes_leave_only_fills_and_count_drawn_instances(tmp_path):
    source = svg(tmp_path, '<defs><rect id="r" width="20" height="30"/></defs>'
                 '<g stroke="black" stroke-width="4"><use href="#r" x="10" y="10"/>'
                 '<use href="#r" x="50" y="10"/><use href="#r" display="none"/></g>'
                 '<rect width="10" height="10" fill="none" stroke="black" stroke-width="4"/>')
    geometry, report = read_svg(source, 100, 200, strokes='ignore', return_report=True)
    assert geometry.equals(box(10, 10, 30, 40).union(box(50, 10, 70, 40)))
    assert report == {'strokes_converted': 0, 'strokes_ignored': 3, 'symbols_resolved': 0}


@pytest.mark.parametrize('mode', ['refuse', 'metal', 'ignore'])
def test_hairlines_and_invisible_strokes_keep_existing_behaviour_in_every_mode(tmp_path, mode):
    source = svg(tmp_path, '<path stroke="black" stroke-width="0.1" stroke-dasharray="2 3" '
                 'd="M10 10H90V190H10Z"/><path fill="none" stroke="black" stroke-width="0.1" d="M0 0L50 50"/>'
                 '<path fill="none" stroke="black" stroke-width="5" stroke-opacity="0" d="M0 0L50 50"/>')
    geometry, report = read_svg(source, 100, 200, strokes=mode, return_report=True)
    assert geometry.equals(PLATE)
    assert report == {'strokes_converted': 0, 'strokes_ignored': 0, 'symbols_resolved': 0}
    with pytest.raises(InputError, match='ouvert'):
        read_svg(svg(tmp_path, '<path stroke="black" stroke-width="0.1" d="M10 10H90V190"/>'),
                 100, 200, strokes=mode)


@pytest.mark.parametrize('tag', ['path d="M20 30H60"', 'line x1="20" y1="30" x2="60" y2="30"',
                                 'polyline points="20,30 60,30"'])
@pytest.mark.parametrize('cap,area', [('butt', 400), ('square', 500), ('round', 400+25*math.pi)])
def test_open_strokes_use_svg_caps(tmp_path, tag, cap, area):
    source = svg(tmp_path, f'<{tag} fill="none" stroke="black" stroke-width="10" stroke-linecap="{cap}"/>')
    geometry = read_svg(source, 100, 200, .001, strokes='metal')
    assert geometry.area == pytest.approx(area, abs=.03)
    assert read_svg(source, 100, 200, strokes='ignore').is_empty
    with pytest.raises(InputError, match='traits'):
        read_svg(source, 100, 200)


@pytest.mark.parametrize('join,limit,area', [('miter', 4, 800), ('miter', 1, 787.5), ('bevel', 4, 787.5),
                                          ('round', 4, 775+25*math.pi/4),
                                          ('miter', 101, 775+25*math.pi/4)])
def test_stroke_joins_and_miter_limit_follow_svg(tmp_path, join, limit, area):
    source = svg(tmp_path, f'<style>.line{{stroke-linejoin:{join};stroke-miterlimit:{limit}}}</style>'
                 '<g fill="none" stroke="black" stroke-width="10" stroke-linecap="butt">'
                 '<path class="line" d="M20 20H60V60"/></g>')
    geometry = read_svg(source, 100, 200, .001, strokes='metal')
    assert geometry.area == pytest.approx(area, abs=.01)


@pytest.mark.parametrize('transform', ['scale(2 3)', 'matrix(2 0 1 3 0 0)'])
def test_stroke_width_and_round_caps_follow_the_entire_affine_transform(tmp_path, transform):
    source = svg(tmp_path, f'<g transform="{transform}"><path fill="none" stroke="black" stroke-width="2px" '
                 'stroke-linecap="round" d="M10 10H20"/></g>')
    geometry = read_svg(source, 200, 400, .001, strokes='metal')
    # Local capsule area: length * width + pi * radius²; total determinant is 2*3*2².
    assert geometry.area == pytest.approx((10*2 + math.pi)*24, abs=.02)


def test_stroke_threshold_uses_transformed_absolute_width(tmp_path):
    source = svg(tmp_path, '<g transform="scale(2)"><path stroke="black" stroke-width="0.03mm" '
                 'd="M10 10H40V90H10Z"/></g>')
    with pytest.raises(InputError, match='traits'):
        read_svg(source, 100, 200)
    radius = .03*96/25.4
    geometry = read_svg(source, 100, 200, strokes='metal')
    assert geometry.area == pytest.approx((60+2*radius)*(160+2*radius))


@pytest.mark.parametrize('element,area', [('circle cx="50" cy="50" r="10"', 80*math.pi),
                                         ('path d="M40 50A10 10 0 0 1 60 50"', 44*math.pi)])
def test_curved_strokes_have_the_expected_annulus_or_capsule_area(tmp_path, element, area):
    source = svg(tmp_path, f'<{element} fill="none" stroke="black" stroke-width="4" stroke-linecap="round"/>')
    assert read_svg(source, 100, 200, .001, strokes='metal').area == pytest.approx(area, abs=.04)


@pytest.mark.parametrize('mode', ['refuse', 'metal', 'ignore'])
def test_filled_open_paths_still_require_explicit_closure(tmp_path, mode):
    source = svg(tmp_path, '<path stroke="black" stroke-width="4" d="M10 10H90V190"/>')
    with pytest.raises(InputError, match='traits' if mode == 'refuse' else 'ouvert'):
        read_svg(source, 100, 200, strokes=mode)


@pytest.mark.parametrize('attributes,reason', [('stroke-opacity="0.5"', 'Transparence du trait'),
                                             ('vector-effect="non-scaling-stroke"', 'Effet vectoriel'),
                                             ('stroke-linejoin="arcs"', 'jointure'),
                                             ('stroke-linecap="triangle"', 'Extrémité')])
def test_uninterpreted_stroke_effects_are_refused(tmp_path, attributes, reason):
    source = svg(tmp_path, f'<path fill="none" stroke="black" stroke-width="4" {attributes} d="M10 10H90"/>')
    with pytest.raises(InputError, match=reason):
        read_svg(source, 100, 200, strokes='metal')


@pytest.mark.parametrize('dash', ['2 3', '0, 2', '1mm 2mm', '10% 20%'])
def test_dashed_metal_is_refused_clearly(tmp_path, dash):
    source = svg(tmp_path, f'<path fill="none" stroke="black" stroke-width="4" stroke-dasharray="{dash}" '
                 'd="M10 10H90"/>')
    with pytest.raises(InputError, match='pointillés.*stroke-dasharray'):
        read_svg(source, 100, 200, strokes='metal')
    assert read_svg(source, 100, 200, strokes='ignore').is_empty


@pytest.mark.parametrize('dash', ['none', '0', '0, 0px'])
def test_zero_dasharray_is_solid(tmp_path, dash):
    source = svg(tmp_path, f'<path fill="none" stroke="black" stroke-width="4" stroke-dasharray="{dash}" '
                 'd="M10 10H90"/>')
    assert read_svg(source, 100, 200, strokes='metal').area == pytest.approx(80*4)


def test_strokes_are_metal_after_the_fill_and_before_later_elements(tmp_path):
    source = svg(tmp_path, '<rect width="100" height="200"/>'
                 '<rect x="10" y="10" width="80" height="180" fill="white" stroke="white" stroke-width="4"/>'
                 '<rect x="8" y="8" width="10" height="10" fill="white"/>')
    expected = box(0, 0, 100, 200).difference(box(12, 12, 88, 188)).difference(box(8, 8, 18, 18))
    assert read_svg(source, 100, 200, strokes='metal').equals(expected)


def test_each_closed_subpath_is_stroked_even_without_a_fill_boundary(tmp_path):
    source = svg(tmp_path, '<path fill="none" stroke="black" stroke-width="2" '
                 'd="M10 10H90V190H10Z M20 20H80V180H20Z"/>')
    geometry, report = read_svg(source, 100, 200, strokes='metal', return_report=True)
    assert geometry.area == pytest.approx(2*(80+180)*2 + 2*(60+160)*2)
    assert report['strokes_converted'] == 1


def test_unknown_stroke_mode_is_refused(tmp_path):
    with pytest.raises(InputError, match='Mode de traits'):
        read_svg(svg(tmp_path, '<rect width="10" height="10"/>'), 100, 200, strokes='guess')


def test_symbol_viewbox_use_size_transform_and_inherited_style(tmp_path):
    source = svg(tmp_path, '<symbol id="s" viewBox="5 10 20 40"><rect x="5" y="10" width="20" height="40"/></symbol>'
                 '<g transform="translate(10 10)"><use href="#s" width="40" height="80"/>'
                 '<use href="#s" x="50" width="20" height="40"/></g>')
    geometry, report = read_svg(source, 100, 200, return_report=True)
    assert geometry.equals(box(10, 10, 50, 90).union(box(60, 10, 80, 50)))
    assert report == {'strokes_converted': 0, 'strokes_ignored': 0, 'symbols_resolved': 2}
    source = svg(tmp_path, '<rect width="100" height="200"/><defs><symbol id="s" viewBox="0 0 10 10">'
                 '<rect width="10" height="10"/></symbol></defs>'
                 '<use href="#s" x="10" y="20" width="20" height="20" fill="white"/>')
    assert read_svg(source, 100, 200).equals(box(0, 0, 100, 200).difference(box(10, 20, 30, 40)))


@pytest.mark.parametrize('ratio,bounds', [('', (20, 20, 40, 60)), ('xMaxYMin meet', (30, 20, 50, 60)),
                                         ('xMidYMid slice', (10, 20, 50, 60))])
def test_symbol_aspect_ratio_alignment_and_viewport_clipping(tmp_path, ratio, bounds):
    attr = f'preserveAspectRatio="{ratio}"' if ratio else ''
    source = svg(tmp_path, f'<defs><symbol id="s" viewBox="0 0 10 20" {attr}>'
                 '<rect width="10" height="20"/></symbol></defs>'
                 '<use href="#s" x="10" y="20" width="40" height="40"/>')
    assert read_svg(source, 100, 200).equals(box(*bounds))


def test_nonuniform_symbol_viewport_is_explicitly_refused(tmp_path):
    source = svg(tmp_path, '<symbol id="s" viewBox="0 0 10 20" preserveAspectRatio="none">'
                 '<rect width="10" height="20"/></symbol><use href="#s" width="40" height="40"/>')
    with pytest.raises(InputError, match='Symbole.*non uniforme'):
        read_svg(source, 100, 200)


@pytest.mark.parametrize('size', ['', 'width="100%" height="100%"', 'width="100" height="200"'])
def test_symbol_default_dimensions_and_uniform_none_mapping(tmp_path, size):
    source = svg(tmp_path, '<symbol id="s" viewBox="0 0 10 20" preserveAspectRatio="none">'
                 f'<rect width="10" height="20"/></symbol><use href="#s" {size}/>')
    assert read_svg(source, 100, 200).equals(box(0, 0, 100, 200))


def test_symbol_scaling_applies_to_strokes_and_clips_both_paints(tmp_path):
    source = svg(tmp_path, '<symbol id="s" viewBox="0 0 10 20"><rect width="10" height="20"/></symbol>'
                 '<use href="#s" x="10" y="10" width="20" height="40" fill="none" stroke="black" stroke-width="2"/>')
    geometry, report = read_svg(source, 100, 200, strokes='metal', return_report=True)
    assert geometry.equals(box(10, 10, 30, 50).difference(box(12, 12, 28, 48)))
    assert report == {'strokes_converted': 1, 'strokes_ignored': 0, 'symbols_resolved': 1}


@pytest.mark.parametrize('viewbox', ['0 0 0 20', '0 0 -10 20', '0 0 20', ''])
def test_invalid_symbol_viewbox_is_refused(tmp_path, viewbox):
    source = svg(tmp_path, f'<symbol id="s" viewBox="{viewbox}"><rect width="10" height="20"/></symbol>'
                 '<use href="#s" width="20" height="40"/>')
    with pytest.raises(InputError, match='viewBox de symbole'):
        read_svg(source, 100, 200)


def test_unreferenced_symbols_are_never_drawn(tmp_path):
    source = svg(tmp_path, '<symbol viewBox="invalid"><text>Unused</text></symbol>'
                 '<g><symbol><rect width="100" height="200" fill="white"/></symbol></g>'
                 '<path d="M10 10H90V190H10Z"/>')
    geometry, report = read_svg(source, 100, 200, return_report=True)
    assert geometry.equals(PLATE) and report['symbols_resolved'] == 0


def test_symbol_without_viewbox_is_a_group_and_nested_uses_are_counted(tmp_path):
    source = svg(tmp_path, '<symbol id="outer"><use href="#inner"/></symbol>'
                 '<symbol id="inner"><rect width="20" height="30"/></symbol>'
                 '<use href="#outer" x="10" y="10"/>')
    geometry, report = read_svg(source, 100, 200, return_report=True)
    assert geometry.equals(box(10, 10, 30, 40)) and report['symbols_resolved'] == 2


def test_circular_symbol_references_still_refuse(tmp_path):
    source = svg(tmp_path, '<symbol id="loop"><use href="#loop"/></symbol><use href="#loop"/>')
    with pytest.raises(InputError, match='circulaires'):
        read_svg(source, 100, 200)


def test_a_line_is_dropped_only_once_its_thick_stroke_is_handled(tmp_path):
    thick = svg(tmp_path, '<rect width="20" height="200"/><line x1="40" y1="50" x2="90" y2="50" stroke="black" stroke-width="10"/>')
    assert read_svg(thick, 100, 200, strokes="ignore").area == pytest.approx(4000)
    assert read_svg(thick, 100, 200, strokes="metal").area == pytest.approx(4500)
    hairline = svg(tmp_path, '<rect width="20" height="200"/><line x1="40" y1="50" x2="90" y2="50" stroke="black" stroke-width="0.01"/>')
    for mode in ("refuse", "metal", "ignore"):
        with pytest.raises(InputError, match="line"):
            read_svg(hairline, 100, 200, strokes=mode)
