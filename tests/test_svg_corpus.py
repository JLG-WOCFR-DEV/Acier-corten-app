"""Small, named editor exports compared with independently authored geometry."""

import json
from pathlib import Path
import subprocess
import sys

import pytest
from shapely import from_wkt

from oxypanel.model import InputError
from oxypanel.svg import read_svg

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests/corpus/svg"
CASES = json.loads((CORPUS / "cases.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["file"])
def test_editor_export_matches_geometry_or_explicit_refusal(case):
    source = CORPUS / case["file"]
    if "refusal" in case:
        with pytest.raises(InputError, match=case["refusal"]) as error:
            read_svg(source, case["width_mm"], case["height_mm"])
        assert error.value.code == case["code"]  # Current reader exposes no structured refusal code.
    else:
        actual = read_svg(source, case["width_mm"], case["height_mm"])
        expected = from_wkt(source.with_suffix(".wkt").read_text())
        assert actual.is_valid and actual.geom_type == expected.geom_type
        assert actual.symmetric_difference(expected).area < 1e-7
        assert actual.boundary.hausdorff_distance(expected.boundary) < 1e-7
        assert len(actual.interiors) == len(expected.interiors)


def test_corpus_manifest_covers_every_small_fixture():
    assert {case["file"] for case in CASES} == {p.name for p in CORPUS.glob("*.svg")}
    assert {Path(case["file"]).stem for case in CASES if "refusal" not in case} == {p.stem for p in CORPUS.glob("*.wkt")}
    assert all(p.stat().st_size < 4096 for p in CORPUS.iterdir())


def test_checking_corpus_never_regenerates_baselines():
    before = {p.name: p.read_bytes() for p in CORPUS.iterdir()}
    result = subprocess.run([sys.executable, str(ROOT / "scripts/check_svg_corpus.py")], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "area delta" in result.stdout and "expected refusal" in result.stdout
    assert before == {p.name: p.read_bytes() for p in CORPUS.iterdir()}


def test_surfaces_merged_together_keep_the_painting_order(tmp_path):
    """Les surfaces de métal consécutives sont fusionnées d'un coup ; un vide ne retire que ce qui est peint avant lui."""
    from shapely.geometry import box
    from shapely.ops import unary_union

    from oxypanel.svg import MERGED_RUN

    # 300 surfaces avant le vide (fusion groupée), 100 après (une à une, sous le seuil).
    squares = [(x, y) for x in range(2, 98, 5) for y in range(2, 98, 5)]
    assert len(squares[:300]) > MERGED_RUN > len(squares[300:]) > 0
    before = "".join(f'<rect x="{x}" y="{y}" width="3" height="3"/>' for x, y in squares[:300])
    after = "".join(f'<rect x="{x}" y="{y}" width="3" height="3"/>' for x, y in squares[300:])
    path = tmp_path / "order.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        f'{before}<rect x="0" y="0" width="100" height="50" fill="white"/>'
        f'<rect x="20" y="20" width="30" height="10"/>{after}</svg>'
    )
    expected = unary_union([box(x, y, x + 3, y + 3) for x, y in squares[:300]]).difference(box(0, 0, 100, 50))
    expected = unary_union([expected, box(20, 20, 50, 30), *(box(x, y, x + 3, y + 3) for x, y in squares[300:])])
    geometry = read_svg(path, 100, 100, 0.01)
    assert geometry.symmetric_difference(expected).area < 1e-9
    assert geometry.covers(box(21, 21, 49, 29)) and not geometry.intersects(box(2.5, 2.5, 4.5, 4.5))
    assert geometry.covers(box(2.5, 52.5, 4.5, 54.5))
