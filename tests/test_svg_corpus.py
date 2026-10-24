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
