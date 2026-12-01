from pathlib import Path
import runpy

import pytest

from oxypanel.mechanical_case import Loads, MechanicalCase


def test_wind_case_adds_600_pa_normal_to_the_same_self_weight(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    wind_case = runpy.run_path(str(folder / "study_leaf_wind.py"))["wind_case"]
    case = MechanicalCase("fixture", "panel.svg", 400, 400, 3, "clamped_bottom", Loads(gravity_m_s2=(0, -9.80665, 0)))
    wind = wind_case(case)
    assert wind.surface_traction() == pytest.approx([0.0, case.surface_traction()[1], 0.0006])
    assert wind.thickness_mm == case.thickness_mm
    assert wind.support == case.support
    assert wind.material == case.material


def test_wind_progress_uses_only_accepted_increments(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    progress = runpy.run_path(str(folder / "study_leaf_wind.py"))["loading_progress"]
    status = """SUMMARY OF JOB INFORMATION
  STEP      INC     ATT  ITRS     TOT TIME     STEP TIME      INC TIME
     1          6     1    11  0.950000E+00  0.950000E+00  0.200000E+00
     1          7     1U    5  0.100000E+01  0.100000E+01  0.500000E-01
     1          7     2     6  0.962500E+00  0.962500E+00  0.125000E-01
"""
    result = progress(status)
    assert result["loading_cutbacks"] == 1
    assert result["last_accepted_loading_pressure_Pa"] == pytest.approx(577.5)
    assert result["accepted_unloading_fraction"] == 0


def test_wind_mesh_comparison_preserves_sign_and_missing_phases(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "scripts"
    monkeypatch.syspath_prepend(str(folder))
    compare = runpy.run_path(str(folder / "study_leaf_wind.py"))["mesh_comparisons"]
    phase = dict(
        peak_normal_mm=-40.0,
        plastic_peak_displacement_mm=50.0,
        max_peeq=0.075,
        plastic_root_peak_MPa=355.0,
    )
    cases = [
        dict(level=4, gravity_and_wind={"loaded": phase}),
        dict(level=5, gravity_and_wind={"loaded": {**phase, "peak_normal_mm": -41.0}, "unloaded": phase}),
        dict(level=6, gravity_and_wind={}),
    ]
    first, second = compare(cases, 0.05)
    assert first["phases"]["loaded"]["peak_normal_mm"]["relative_change"] == pytest.approx(1 / 41)
    assert first["phases"]["loaded"]["peak_normal_mm"]["passed"]
    assert "unloaded" not in first["phases"]
    assert not second["phases"]
