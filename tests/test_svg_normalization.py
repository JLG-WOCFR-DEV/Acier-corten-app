import pytest
from shapely.geometry import box

from oxypanel.model import InputError, Settings
from oxypanel.svg import read_svg
from oxypanel.svg_normalization import normalize


def convert(tmp_path, content, settings=None):
    source = tmp_path / 'source.svg'
    source.write_text(content)
    target = tmp_path / 'normalized.svg'
    receipt = normalize(source, target, settings or Settings(panel_width_mm=200, panel_height_mm=100))
    return receipt, read_svg(target, 200, 100, .15)


@pytest.mark.parametrize('alignment,x,y', [('xMinYMin', 0, 0), ('xMidYMid', 50, 0), ('xMaxYMax', 100, 0)])
def test_meet_alignment_matches_an_explicit_physical_svg(tmp_path, alignment, x, y):
    receipt, geometry = convert(tmp_path, f'<svg xmlns="http://www.w3.org/2000/svg" width="20cm" height="10cm" viewBox="10 20 100 100" preserveAspectRatio="{alignment} meet"><rect x="10" y="20" width="100" height="100"/></svg>')
    assert geometry.symmetric_difference(box(x, y, x+100, y+100)).area < 1e-7
    assert receipt['roundtrip']['passed'] and receipt['roundtrip']['topology_after'] == (1, 0)


@pytest.mark.parametrize('width,height', [('20cm', '10cm'), ('200mm', '100mm'), ('720pt', '360pt'), ('60pc', '30pc'), ('10in', '5in')])
def test_absolute_units_convert_with_one_uniform_project_scale(tmp_path, width, height):
    receipt, geometry = convert(tmp_path, f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 200 100"><rect width="200" height="100"/></svg>')
    assert geometry.equals(box(0, 0, 200, 100))
    assert receipt['source_to_project_mm'][0] == pytest.approx(1)


def test_missing_viewbox_uses_css_user_coordinates_without_guessing_image_dpi(tmp_path):
    receipt, geometry = convert(tmp_path, '<svg xmlns="http://www.w3.org/2000/svg" width="20cm" height="10cm"><rect width="96" height="96"/></svg>')
    assert geometry.bounds == pytest.approx((0, 0, 25.4, 25.4))
    assert receipt['viewport'][2:] == pytest.approx([200*96/25.4, 100*96/25.4])


@pytest.mark.parametrize('extra,child', [('preserveAspectRatio="none"', '<rect width="100" height="100"/>'),
                                        ('preserveAspectRatio="xMidYMid slice"', '<rect width="100" height="100"/>'),
                                        ('transform="translate(2 0)"', '<rect width="100" height="100"/>'),
                                        ('', '<style>rect { fill:red }</style><rect width="100" height="100"/>'),
                                        ('', '<use href="#shape"/>'), ('', '<script/>'),
                                        ('', '<rect width="100" height="100" fill="url(#paint)"/>')])
def test_ambiguous_or_dynamic_rendering_is_refused(tmp_path, extra, child):
    with pytest.raises(InputError):
        convert(tmp_path, f'<svg xmlns="http://www.w3.org/2000/svg" width="20cm" height="10cm" viewBox="0 0 100 100" {extra}>{child}</svg>')
    assert not (tmp_path / 'normalized.svg').exists()
    assert not list(tmp_path.glob('*.normalizing.svg'))


def test_unused_editor_information_is_removed_without_affecting_metal(tmp_path):
    receipt, geometry = convert(tmp_path, '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" width="20cm" height="10cm" viewBox="0 0 200 100"><metadata><foreign xmlns="urn:metadata"/></metadata><sodipodi:namedview/><defs><path id="unused" d="M0 0H1V1Z"/></defs><rect inkscape:label="metal" width="200" height="100"/></svg>')
    assert geometry.equals(box(0, 0, 200, 100))
    assert receipt['removed_unused_defs'] == 1 and receipt['removed_editor_metadata'] == 3


@pytest.mark.parametrize('viewport', ['0 0 100px 100px', '0,,0,100,100'])
def test_viewbox_requires_four_valid_unitless_coordinates(tmp_path, viewport):
    with pytest.raises(InputError):
        convert(tmp_path, f'<svg xmlns="http://www.w3.org/2000/svg" width="20cm" height="10cm" viewBox="{viewport}"><rect width="100" height="100"/></svg>')
    assert not (tmp_path / 'normalized.svg').exists()
