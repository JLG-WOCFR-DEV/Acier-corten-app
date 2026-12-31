"""Net areas behind the mass shown by the weight card (desktop/tests/weightAccount.test.mjs)."""
from pathlib import Path

import pytest

from oxypanel.svg import read_svg

PILOT = Path(__file__).resolve().parents[1] / "benchmarks/claustras-oxymax"


def test_reinforced_pilot_sheet_weighs_7_065_g_more():
    thin, reinforced = (read_svg(PILOT / f"feuille-{name}.svg", 400, 400).area for name in ("fin", "renforce"))
    assert (thin, reinforced) == (47047.890625, 47347.890625)
    assert (reinforced - thin) * 3 * 7850e-9 * 1000 == pytest.approx(7.065, abs=1e-9)
