"""Roadmap C6: a command loads the geometry libraries only when it needs them."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HEAVY = ("scipy", "svgpathtools", "ezdxf")


def _loaded_after(code):
    script = code + f"\nimport sys, json; print(json.dumps([name for name in {HEAVY!r} if name in sys.modules]))"
    done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120,
                          env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.splitlines()[-1])


def test_opening_a_project_loads_neither_scipy_nor_ezdxf(tmp_path):
    project = str(tmp_path / "motif")
    create = f"from oxypanel.motif_catalog import open_motif\nopen_motif({project!r}, 'atelier-chevrons')"
    subprocess.run([sys.executable, "-c", create], check=True, timeout=120,
                   env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    code = f"import oxypanel.desktop_worker\nfrom oxypanel import projects\nassert projects.snapshot({project!r})['project']"
    assert _loaded_after(code) == []


def _preloaded(request):
    script = ("import json, sys\nfrom oxypanel import desktop_worker\ndesktop_worker.preload()\n"
              f"print(json.dumps([name for name in {HEAVY!r} if name in sys.modules]), flush=True)\nsys.stdin.read()")
    child = subprocess.Popen([sys.executable, "-c", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                             env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    try:
        if request:
            child.stdin.write(request)
            child.stdin.flush()
        return json.loads(child.stdout.readline())
    finally:
        child.communicate(timeout=60)


def test_a_prepared_worker_loads_everything_while_it_waits():
    assert _preloaded("") == list(HEAVY)


def test_a_worker_stops_preparing_as_soon_as_its_request_is_there():
    assert _preloaded('{"operation": "motif_catalog"}\n') == []


def test_reading_a_path_still_loads_the_libraries(tmp_path):
    code = """
from shapely.geometry import box
from oxypanel.svg import path_points
from oxypanel.dxf import dxf_arcs, read_dxf, write_dxf
assert len(path_points({'d': 'M0 0 C0 10 10 10 10 0 Z'}, 0.01)[0]) > 4
write_dxf(%r, box(0, 0, 100, 50), 50)
assert abs(read_dxf(%r, 50).area - 5000) < 1e-6
assert dxf_arcs(%r)
""" % ((str(tmp_path / "piece.dxf"),) * 3)
    assert set(_loaded_after(code)) == set(HEAVY)
