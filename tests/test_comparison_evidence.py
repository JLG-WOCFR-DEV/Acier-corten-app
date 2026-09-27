"""Portable comparison evidence must cover its drawings and linked results."""
import pytest

from oxypanel import project_comparison_package as package
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import read_json, write_json
from oxypanel.model import InputError
from test_project_comparison import calculate, selections


@pytest.mark.parametrize('study', [False, True])
def test_outer_inventory_must_include_every_result_dependency(tmp_path, monkeypatch, study):
    a = calculate(tmp_path/'a', monkeypatch, study=study)
    b = calculate(tmp_path/'b', monkeypatch, study=study)
    dest = tmp_path/'package'
    package.export_package(*selections(a, b), str(dest))
    tracked = read_json(dest/'manifest.json')
    name = 'A/result/level-1/run.json' if study else 'A/result/run.json'
    assert name in tracked['files']
    del tracked['files'][name]
    write_json(dest/'manifest.json', tracked)
    # The dependency still exists: an incomplete transport inventory must fail
    # before a copier using that inventory silently omits a required proof.
    with pytest.raises(InputError, match='Inventaire'):
        package.inspect_package(dest)


@pytest.mark.parametrize('mutation', ['other_panel', 'empty', 'hidden'])
def test_refreshed_inventory_cannot_hide_a_false_silhouette(tmp_path, monkeypatch, mutation):
    a = calculate(tmp_path/'a', monkeypatch, hole=True)
    b = calculate(tmp_path/'b', monkeypatch)
    dest = tmp_path/'package'
    package.export_package(*selections(a, b), str(dest))
    drawing = dest/'A/geometry.svg'
    if mutation == 'other_panel':
        drawing.write_bytes((dest/'B/geometry.svg').read_bytes())
    elif mutation == 'empty':
        drawing.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    else:
        drawing.write_text(drawing.read_text().replace('<path ', '<path opacity="0" ', 1))
    manifest(dest)
    with pytest.raises(InputError, match='Silhouette'):
        package.inspect_package(dest)
@pytest.mark.parametrize('hole', [False, True])
def test_historical_svg_and_page_remain_readable_after_moving_package(tmp_path, monkeypatch, hole):
    from oxypanel.mechanical_case import MechanicalCase, read_geometry
    from oxypanel.svg import write_svg as historical_writer

    a = calculate(tmp_path/'a', monkeypatch, hole=hole)
    b = calculate(tmp_path/'b', monkeypatch, hole=hole, study=True)
    dest = tmp_path/'package'
    package.export_package(*selections(a, b), str(dest))
    for side in ('A', 'B'):
        case, source = MechanicalCase.load(dest/side/'case.json')
        historical_writer(dest/side/'geometry.svg', read_geometry(case, source), case.width_mm, case.height_mm)
    data = read_json(dest/'comparison.json')
    (dest/'index.html').write_text(package._render_index_v1(data, legacy=True))
    manifest(dest)
    moved = tmp_path/'moved-package'
    dest.rename(moved)
    a.rename(tmp_path/'unavailable-a')
    b.rename(tmp_path/'unavailable-b')
    before = {p.relative_to(moved): p.read_bytes() for p in moved.rglob('*') if p.is_file()}
    assert package.inspect_package(moved)['status'] == 'verified'
    assert before == {p.relative_to(moved): p.read_bytes() for p in moved.rglob('*') if p.is_file()}

