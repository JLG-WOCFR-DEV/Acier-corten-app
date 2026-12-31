from pathlib import Path
import runpy

import pytest


@pytest.fixture
def study(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    return runpy.run_path(str(folder / "study_leaf_plastic.py"))


def test_plastic_deck_preserves_the_load_and_unload(study):
    model = "*MATERIAL,NAME=STEEL\n*ELASTIC\n210000, 0.3\n*SHELL SECTION,ELSET=PLATE,MATERIAL=STEEL\n3\n"
    fields = "*EL PRINT,ELSET=PLATE,FREQUENCY=999999\nS\n*END STEP\n"
    cycle = "*STEP,NLGEOM\n*CLOAD\n1,2,-1\n" + fields + "*STEP,NLGEOM\n*CLOAD,OP=NEW\n1,1,0.\n" + fields
    deck = study["plastic_deck"](model + cycle)
    assert deck.count("*PLASTIC\n355, 0\n") == 1
    assert deck.count("S, PEEQ\n") == 2
    assert deck.replace("*PLASTIC\n355, 0\n", "").replace("S, PEEQ\n", "S\n") == model + cycle
    with pytest.raises(ValueError):
        study["plastic_deck"](deck)


def peeq_block(stamp, strain):
    points = "\n".join(f"         1   {point}  {strain:.6E}" for point in range(1, 10))
    return f" equivalent plastic strain (elem, integ.pnt.,pe)for set PLATE and time {stamp:.6E}\n\n{points}\n\n"


def test_peeq_integrity(study):
    extract = study["read_peeq"]
    loaded = peeq_block(1, 0.001)
    unloaded = peeq_block(2, 0.001)
    assert extract(loaded + unloaded, 1)[2].max() == pytest.approx(0.001)
    with pytest.raises(ValueError, match="incompl"):
        extract(loaded + unloaded, 2)
    with pytest.raises(ValueError, match="cumulée"):
        extract(loaded + peeq_block(2, 0.0005), 1)


def test_refinement_checks_each_residual_peak_against_the_finer_mesh(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    compare = runpy.run_path(str(folder / "refine_leaf_plastic.py"))["compare_peaks"]
    coarse = dict(max_peeq=0.00030, plastic_root_peak_MPa=46.5, plastic_peak_displacement_mm=0.00026)
    fine = dict(max_peeq=0.00032, plastic_root_peak_MPa=47.0, plastic_peak_displacement_mm=0.00027)
    checks = compare(coarse, fine)
    assert checks["max_peeq"]["relative_change"] == pytest.approx(0.0625)
    assert not checks["max_peeq"]["passed"]
    assert checks["plastic_root_peak_MPa"]["passed"]
    assert checks["plastic_peak_displacement_mm"]["passed"]
