"""How much the wind stress read from a straightened photograph depends on where its corners were placed.

A corner cannot be placed better than one arrow step of the dialog. A drawing read from a small photograph
changes by a pixel here and there within that step, and the narrowest band of the panel with it. The whole
import is therefore replayed with every corner moved by one step, and the spread of the stress is kept with
the analysis. The drawing itself is not changed.
"""

import json
import os
from dataclasses import asdict
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from shapely.errors import GEOSException

from .model import InputError, Settings

# One arrow step in StraightenDialog.tsx, as a fraction of the photograph.
STEP = 0.001
# Replays that must succeed before a spread is stated.
MIN_EVALUATED = 8
MAX_PROCESSES = 8
TIMEOUT_S = 120


def shifts():
    """Sixteen moves of the eight coordinates, each up or down by one step: every pair of coordinates meets
    in all four combinations, and every move comes with its opposite."""
    import numpy as np

    signs = np.array([[1]])
    for _ in range(3):
        signs = np.block([[signs, signs], [signs, -signs]])
    return (STEP * np.vstack([signs, -signs])).reshape(-1, 4, 2).tolist()


def moved(corners):
    return [
        [[min(1.0, max(0.0, v + dv)) for v, dv in zip(point, shift)] for point, shift in zip(corners, move)]
        for move in shifts()
    ]


def _replay(picture, corners, request, folder):
    """The stress of each panel read with these corners, by the same steps as the import."""
    from .flatness import governing_stresses
    from .geometry import split_panels
    from .import_framing import read_framed
    from .raster import _vectorize
    from .raster_cleanup import clean
    from .straighten import straighten

    settings, options = Settings(**request["settings"]), request["raster"]
    flat, _ = straighten(picture, corners, request["ratio"])
    source, traced = folder / "flat.png", folder / "traced.svg"
    flat.save(source, compress_level=1)
    _vectorize(
        source,
        traced,
        options["threshold"],
        not options["invert"],
        repair=True,
        reading=options.get("reading", "light"),
    )
    info = {"status": "known", "format": "raster", "units": "px", "width": flat.width, "height": flat.height}
    geometry, _ = read_framed(traced, info, settings, request["framing"])
    geometry, _ = clean(geometry, options, settings)
    return governing_stresses(split_panels(geometry, settings), settings, request["site"], request["E_MPa"])


def main():
    """Child process: a request on standard input, one list of stresses (or null) per set of corners on output."""
    from .raster import normalized_image

    request = json.load(sys.stdin)
    picture = normalized_image(request["photo"])
    results = []
    for corners in request["corners"]:
        with tempfile.TemporaryDirectory(prefix="acier-coins-") as folder:
            try:
                results.append(_replay(picture, corners, request, Path(folder)))
            except (InputError, ValueError, GEOSException):
                results.append(None)
    print(json.dumps(results, allow_nan=False))
    return 0


def _run(requests):
    """Replay every request in its own process. A process that fails or is too slow only loses its replays."""
    children, results = [], []
    deadline = time.monotonic() + TIMEOUT_S
    try:
        for request in requests:
            child = subprocess.Popen(
                [sys.executable, "-I", "-m", "oxypanel.corner_placement"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            children.append(child)
            # Far below the size of a pipe: every child starts at once.
            try:
                child.stdin.write(json.dumps(request))
                child.stdin.close()
            except BrokenPipeError:
                pass
            child.stdin = None
        for child in children:
            try:
                output, _ = child.communicate(timeout=max(0.1, deadline - time.monotonic()))
                results += json.loads(output) if child.returncode == 0 else []
            except (subprocess.TimeoutExpired, ValueError):
                continue
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait()
            child.stdout.close()
    return [item for item in results if item is not None]


def measure(photo, corners, ratio, settings, framing, raster, *, site=None, E_MPa=None):
    """Spread of the governing wind stress over one arrow step around `corners`, panel by panel.

    `ratio` is the width over the height given when the photograph was straightened."""
    corners = moved(corners)
    count = min(MAX_PROCESSES, len(corners), os.cpu_count() or 1)
    common = {
        "photo": str(Path(photo).resolve()),
        "settings": asdict(settings),
        "framing": framing,
        "raster": raster,
        "site": site,
        "E_MPa": E_MPa,
        "ratio": ratio,
    }
    replays = [
        item for item in _run([{**common, "corners": corners[i::count]} for i in range(count)])
        if len(item) == settings.panels
    ]
    panels = []
    for stresses in zip(*replays) if replays else [()] * settings.panels:
        carried = [value for value in stresses if value is not None]
        panels.append(
            {
                "step_percent": 100 * STEP,
                "evaluated": len(stresses),
                "unsupported": len(stresses) - len(carried),
                "stress_MPa": [min(carried), max(carried)] if carried else None,
            }
        )
    return panels


def spread(measured, stress_MPa, yield_MPa):
    """The measured spread with the stress of the drawing itself, and whether it crosses the elastic limit.

    An upper bound of None means that some placements leave a section without any metal."""
    if measured["evaluated"] < MIN_EVALUATED:
        return {**measured, "stress_MPa": None, "yield_ratio": None, "decides": False}
    values = [*(measured["stress_MPa"] or []), *([] if stress_MPa is None else [stress_MPa])]
    low = min(values) if values else None
    high = None if measured["unsupported"] or stress_MPa is None else max(values)
    ratio = [low / yield_MPa, high / yield_MPa if high is not None else None] if values and yield_MPa else None
    holds = low is not None and (ratio is None or ratio[0] <= 1)
    fails = high is None or (ratio is not None and ratio[1] > 1)
    return {**measured, "stress_MPa": [low, high] if values else None, "yield_ratio": ratio, "decides": holds and fails}


if __name__ == "__main__":
    raise SystemExit(main())
