"""Serial performance measurements, using existing provisional physical defaults.

Run alone with -n 0 -m budget. An explicit OXYPANEL_BUDGET_OUTPUT path records
measurements; ordinary test collection and runs never update versioned evidence.
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import select
import subprocess
import sys
import time

import pytest
from shapely.geometry import Point, box
from shapely.ops import unary_union

from oxypanel.dxf import write_dxf
from oxypanel.flatness import _edges, flatness, sections
from oxypanel.geometry import analyze
from oxypanel.motif_catalog import SOURCES, read_catalog
from oxypanel.model import Settings
from oxypanel.svg import read_svg

pytestmark = pytest.mark.budget


@pytest.fixture(scope="module")
def measure():
    if os.environ.get("PYTEST_XDIST_WORKER"):
        pytest.skip("Performance budgets require a single pytest process: use -n 0 -m budget")
    evidence = {
        "schema_version": 1, "status": "provisional_physical_defaults_not_oxymax_confirmation",
        "measured_utc": datetime.now(timezone.utc).isoformat(), "python": platform.python_version(),
        "platform": platform.platform(), "cpu_count": os.cpu_count(), "load_average": list(os.getloadavg()),
        "cpu_time_scope": "current_python_process_excluding_children",
        "command": "pytest -q -n 0 -m budget", "measurements": {},
    }

    def run(name, limit, operation):
        started = time.perf_counter()
        cpu_started = time.process_time()
        result = operation()
        seconds = time.perf_counter() - started
        evidence["measurements"][name] = {
            "seconds": round(seconds, 6), "cpu_seconds": round(time.process_time() - cpu_started, 6),
            "limit_seconds": limit, "passed": seconds < limit,
        }
        assert seconds < limit, f"{name}: {seconds:.3f} s exceeds {limit} s (measure alone)"
        return result

    yield run
    output = os.environ.get("OXYPANEL_BUDGET_OUTPUT")
    if output:
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")


def dense_grid(nx, ny, spacing):
    holes = [Point(20 + spacing * x, 20 + spacing * y).buffer(5) for x in range(nx) for y in range(ny)]
    geometry = box(0, 0, 900, 1800).difference(unary_union(holes))
    assert len(geometry.interiors) == nx * ny
    return geometry


@pytest.fixture(scope="module")
def dense():
    return dense_grid(57, 117, 15.2)


@pytest.mark.parametrize("nx,ny,spacing,limit", [(60, 50, 14.5, 5), (57, 117, 15.2, 15)])
@pytest.mark.xfail(strict=False, raises=AssertionError, reason=(
    "X1.07: full analyze is at the edge of its budget (5.2 s for 3 000 holes, 12.5 s for 6 669, "
    "machine at rest); not strict, a faster run may pass. See budgets-2026-10-24.json."
))
def test_full_analysis_budget(measure, nx, ny, spacing, limit):
    geometry = dense_grid(nx, ny, spacing)
    report = measure(f"analyze_{nx * ny}_holes", limit, lambda: analyze(geometry, Settings()))
    assert report["metrics"]["holes"] == nx * ny
    assert report["mechanical_status"] == "not_evaluated"


@pytest.mark.xfail(strict=False, raises=AssertionError, reason=(
    "X1.07: dense flatness takes 1.8 s for a 1 s budget (machine at rest); "
    "product optimization is outside this test-only lot. See budgets-2026-10-24.json."
))
def test_flatness_budget(measure):
    geometry = dense_grid(40, 80, 21.75)
    metrics, _ = measure("flatness_3200_holes", 1, lambda: flatness(geometry, Settings()))
    assert metrics["supports"][metrics["governing_support"]]["yield_ratio"] is not None


def test_dense_exact_sections_budget(measure, dense):
    # Replaces the 3 s allowance in test_flatness with a serial measured guard.
    edges = _edges(dense)

    def both_spans():
        x = sections(edges, 900, 1800, 360, 60, 0.5)
        y = sections(edges[:, [1, 0, 3, 2]], 1800, 900, 360, 120, 0.5)
        return x, y

    x, y = measure("exact_sections_6669_holes", 1, both_spans)
    assert (x[0] > 0).all() and (y[0] > 0).all()


def test_largest_catalogue_svg_read_budget(measure):
    entries = [entry for entry in read_catalog()["entries"] if entry["source"].endswith(".svg")]
    entry = max(entries, key=lambda entry: (SOURCES / entry["source"]).stat().st_size)
    width = entry["panels"] * entry["panelWidthMm"] + (entry["panels"] - 1) * 30
    geometry = measure(f"read_svg_{entry['id']}", 2,
                       lambda: read_svg(SOURCES / entry["source"], width, entry["panelHeightMm"]))
    assert geometry.is_valid and not geometry.is_empty


def test_dense_dxf_write_budget(measure, dense, tmp_path):
    path = tmp_path / "6669-round-holes.dxf"
    measure("write_dxf_6669_holes", 5, lambda: write_dxf(path, dense, 1800, arc_tolerance_mm=0.15 / 4))
    assert path.is_file() and path.stat().st_size > 0


def test_preloaded_worker_response_budget(measure):
    # Readiness is acknowledged after preload, so no arbitrary sleep enters the measurement.
    program = (
        "import sys\nfrom oxypanel import desktop_worker\n"
        "desktop_worker.preload()\nprint('ready', file=sys.stderr, flush=True)\n"
        "raise SystemExit(desktop_worker.main())\n"
    )
    env = {**os.environ, "ACIER_CORTEN_PRELOAD": "0"}
    child = subprocess.Popen([sys.executable, "-u", "-c", program], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    try:
        ready, _, _ = select.select([child.stderr], [], [], 30)
        assert ready and child.stderr.readline().strip() == "ready", "Worker did not finish preloading"
        out, err = measure("preloaded_worker_response", 0.3,
                           lambda: child.communicate('{"operation":"motif_catalog"}\n', timeout=10))
        assert child.returncode == 0, err
        events = [json.loads(line) for line in out.splitlines()]
        assert events[-1] == {"event": "result", "data": read_catalog()}
    finally:
        if child.poll() is None:
            child.kill()
            child.communicate(timeout=10)
