"""Versioned conversion corpus and real JSON-line worker latency/RSS protocol."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import random
import signal
import subprocess
import tempfile
import time

from PIL import Image, ImageDraw

from oxypanel import projects

VERSION = 1
CASES = ("silhouette", "arbre", "dense", "bruit", "transparence", "portrait", "triptyque")


def corpus(destination, sizes=(1024, 2048)):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    rows = []
    for size in sizes:
        for case in CASES:
            width, height = (size // 2, size) if case == "portrait" else (size, size // 2)
            image = Image.new(
                "RGBA" if case == "transparence" else "RGB",
                (width, height),
                (0, 0, 0, 0) if case == "transparence" else "white",
            )
            draw = ImageDraw.Draw(image)

            def rect(coords, fill="black"):
                draw.rectangle(
                    tuple(round(v * (width if i % 2 == 0 else height)) for i, v in enumerate(coords)), fill=fill
                )

            if case == "arbre":
                rect((0.46, 0.15, 0.54, 0.94))
                rect((0.05, 0.9, 0.95, 0.98))
                for i in range(6):
                    y = 0.22 + i * 0.1
                    draw.line(
                        [
                            (int(width * 0.1), int(height * (y - 0.13))),
                            (int(width * 0.5), int(height * y)),
                            (int(width * 0.9), int(height * (y - 0.13))),
                        ],
                        fill="black",
                        width=max(2, size // 80),
                    )
            elif case == "triptyque":
                # One connected master; the join in the first gap is removed.
                for coords in [
                    (0, 0, 200 / 620, 1),
                    (190 / 620, 0.45, 1, 0.55),
                    (202 / 620, 0.45, 208 / 620, 0.85),
                    (206 / 620, 0.75, 370 / 620, 0.85),
                    (350 / 620, 0.65, 370 / 620, 0.85),
                ]:
                    rect(coords)
            else:
                rect((0.06, 0.1, 0.94, 0.9))
                if case == "dense":
                    for x in range(20):
                        for y in range(8):
                            cx, cy = width * (0.1 + x * 0.042), height * (0.17 + y * 0.09)
                            radius = min(width, height) * 0.017
                            draw.ellipse(
                                (round(cx - radius), round(cy - radius), round(cx + radius), round(cy + radius)),
                                fill="white",
                            )
                elif case == "bruit":
                    rect((0.12, 0.22, 0.88, 0.78), "white")
                    rng = random.Random(20261011)
                    for _ in range(80):
                        x, y = (
                            rng.randrange(round(width * 0.15), round(width * 0.85)),
                            rng.randrange(round(height * 0.26), round(height * 0.74)),
                        )
                        radius = max(1, size // 600)
                        draw.rectangle((x, y, x + radius, y + radius), fill="black")
                elif case == "transparence":
                    rect((0.2, 0.25, 0.8, 0.75), (0, 0, 0, 0))
                    rect((0.25, 0.3, 0.38, 0.7), (0, 0, 0, 200))
                    rect((0.5, 0.3, 0.63, 0.7), (0, 0, 0, 40))
                else:
                    rect((0.25, 0.3, 0.75, 0.7), "white")
            path = destination / f"{case}-{size}.png"
            image.save(path)
            settings = {
                "panel_width_mm": 200 if case in ("portrait", "triptyque") else 400,
                "panel_height_mm": 400 if case == "portrait" else 310 if case == "triptyque" else 200,
                "panels": 3 if case == "triptyque" else 1,
                "gap_mm": 10 if case == "triptyque" else 30,
            }
            rows.append(
                {
                    "id": f"{case}-{size}",
                    "category": case,
                    "path": path.name,
                    "width_px": width,
                    "height_px": height,
                    "bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "settings": settings,
                    "raster": {"threshold": 128, "invert": False},
                }
            )
    manifest = {
        "schema_version": VERSION,
        "kind": "ImportInspectorCorpus",
        "seed": 20261011,
        "rows": rows,
        "scope": "synthetic fixed PNGs; seven motif families, two resolutions, no solver or supplier qualification",
    }
    (destination / "corpus.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    return manifest


def rss_tree(pid):
    """Sample current RSS for the worker and its live descendants, in KiB."""
    stack, seen, total = [pid], set(), 0
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        try:
            for line in Path(f"/proc/{current}/status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1])
            children = Path(f"/proc/{current}/task/{current}/children").read_text()
            stack.extend(int(child) for child in children.split())
        except (FileNotFoundError, ProcessLookupError):
            pass
    return total


def timed_worker(repository, payload, environment, timeout=120):
    started = time.perf_counter()
    peak, samples = 0, 0
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(
            [str(repository / ".venv/bin/python"), "-I", "-u", "-m", "oxypanel.desktop_worker"],
            stdin=subprocess.PIPE,
            stdout=stdout,
            stderr=stderr,
            cwd=repository,
            env=environment,
            start_new_session=True,
        )
        process.stdin.write(json.dumps(payload).encode())
        process.stdin.close()
        try:
            while process.poll() is None:
                peak = max(peak, rss_tree(process.pid))
                samples += 1
                if time.perf_counter() - started > timeout:
                    raise RuntimeError("Worker benchmark timed out")
                time.sleep(0.01)
        except BaseException:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            raise
        elapsed = time.perf_counter() - started
        stdout.seek(0)
        stderr.seek(0)
        events = [json.loads(line) for line in stdout.read().decode().splitlines()]
        if process.returncode != 0:
            raise RuntimeError((payload["operation"], events, stderr.read().decode()))
        response = next(e["data"] for e in events if e["event"] == "result")
        return response, {
            "seconds": elapsed,
            "sampled_tree_peak_rss_kib": peak,
            "rss_samples": samples,
            "reply_bytes": len(json.dumps(response, ensure_ascii=False).encode()),
        }


def quantile(values, q):
    return sorted(values)[max(0, math.ceil(q * len(values)) - 1)]


def run(repository, destination, samples, sizes=(2048,)):
    started_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = corpus(repository / "benchmarks/import-inspector")
    measured_rows = [row for row in manifest["rows"] if max(row["width_px"], row["height_px"]) in sizes]
    records = []
    cpu = next(
        (
            line.split(":", 1)[1].strip()
            for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("model name")
        ),
        "unknown",
    )
    machine = {
        "system": platform.platform(),
        "python": platform.python_version(),
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "affinity_cpus": len(os.sched_getaffinity(0)),
        "load_start": list(os.getloadavg()),
        "meminfo_kib": {
            line.split(":")[0]: int(line.split()[1])
            for line in Path("/proc/meminfo").read_text().splitlines()
            if line.split(":")[0] in ("MemTotal", "MemAvailable")
        },
        "cgroup_cpu_max": Path("/sys/fs/cgroup/cpu.max").read_text().strip()
        if Path("/sys/fs/cgroup/cpu.max").is_file()
        else None,
        "cgroup_memory_max": Path("/sys/fs/cgroup/memory.max").read_text().strip()
        if Path("/sys/fs/cgroup/memory.max").is_file()
        else None,
        "versions": {
            name: importlib.metadata.version(name) for name in ("Pillow", "vtracer", "shapely", "numpy", "ezdxf")
        },
    }
    with tempfile.TemporaryDirectory(prefix="acier-i307-benchmark-") as directory:
        base = Path(directory)
        environment = {**os.environ, "XDG_DATA_HOME": str(base / "data")}
        for row in measured_rows:
            source = repository / "benchmarks/import-inspector" / row["path"]
            cold = projects.new_project(base / (row["id"] + "-cold"), source, row["settings"])
            warm = projects.new_project(base / (row["id"] + "-warm"), source, row["settings"])
            warm = projects.analyze_project(warm["path"])
            report = warm["source_import"]["contract"]
            signature = None
            for iteration in range(samples):
                for mode, snapshot in [("cold", cold), ("warm", warm)]:
                    p = snapshot["project"]
                    root = Path(snapshot["path"])
                    before = (root / "project.json").read_bytes()
                    payload = {
                        "operation": "preview_import",
                        "path": str(root),
                        "expected_updated_utc": p["updated_utc"],
                        "expected_source_sha256": p["source"]["sha256"],
                        "expected_revision": p["active_revision"],
                        "settings": p["settings"],
                        "raster": p["raster"],
                        "panel": 2 if row["category"] == "triptyque" else 1,
                    }
                    response, measure = timed_worker(repository, payload, environment)
                    assert response["reused_geometry"] == (mode == "warm")
                    assert (root / "project.json").read_bytes() == before
                    actual = hashlib.sha256(
                        json.dumps([response["layers"], response["cleanup"]], sort_keys=True).encode()
                    ).hexdigest()
                    signature = signature or actual
                    assert actual == signature, (row["id"], mode, iteration, "non deterministic geometry/layers")
                    records.append({"case": row["id"], "mode": mode, "iteration": iteration, **measure})
                if (iteration + 1) % 5 == 0:
                    print(row["id"], iteration + 1, "/", samples, flush=True)
            summary = {
                "case": row["id"],
                "settings": row["settings"],
                "pixel_to_mm": report["physical_mapping"],
                "panels": [
                    {"index": p["index"], "status": p["geometry_status"], "metrics": p["metrics"]}
                    for p in warm["panels"]
                ],
                "geometry_signature": signature,
            }
            (destination / (row["id"] + "-quality.json")).write_text(
                json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
            )
            print(row["id"], "completed", flush=True)
            (destination / "samples.json").write_text(json.dumps(records, indent=2) + "\n")
    machine["load_end"] = list(os.getloadavg())
    summaries = []
    for row in measured_rows:
        for mode in ("cold", "warm"):
            group = [r for r in records if r["case"] == row["id"] and r["mode"] == mode]
            values = [r["seconds"] for r in group]
            memory = [r["sampled_tree_peak_rss_kib"] for r in group]
            summaries.append(
                {
                    "case": row["id"],
                    "mode": mode,
                    "samples": len(group),
                    "p50_seconds": quantile(values, 0.5),
                    "p95_seconds": quantile(values, 0.95),
                    "max_seconds": max(values),
                    "rss_p95_kib": quantile(memory, 0.95),
                    "rss_max_kib": max(memory),
                    "reply_bytes_max": max(r["reply_bytes"] for r in group),
                }
            )
    result = {
        "schema_version": 1,
        "kind": "ImportInspectorBenchmark",
        "samples_per_case_mode": samples,
        "long_edges_measured": list(sizes),
        "started_utc": started_utc,
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "machine": machine,
        "protocol": {
            "clock": "perf_counter",
            "percentiles": "nearest rank",
            "rss": "live worker + descendants RSS sampled every 10 ms; sampled maximum, not JS/native memory",
            "cold": "fresh worker, imported source, no analyzed revision; full conversion and preview",
            "warm": "fresh worker, unchanged analyzed revision reused; includes startup and file/contract checks",
            "os_cache_reset": False,
            "parallel_requests": False,
            "scope": "worker JSON end to end after project import; no UI debounce or JS cache",
        },
        "results": summaries,
    }
    (destination / "benchmark.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def quality(repository, destination):
    """Independent digital topology/area reference and physical transform checks."""
    import numpy as np
    from scipy.ndimage import label
    from oxypanel.geometry import polygons
    from oxypanel.svg import read_svg

    manifest = corpus(repository / "benchmarks/import-inspector")
    checks = []
    with tempfile.TemporaryDirectory(prefix="acier-i307-quality-") as directory:
        for row in manifest["rows"]:
            source = repository / "benchmarks/import-inspector" / row["path"]
            with Image.open(source) as im:
                rgba = im.convert("RGBA")
                white = Image.new("RGBA", im.size, "white")
                metal = np.asarray(Image.alpha_composite(white, rgba).convert("L")) < 128
            _, components = label(metal)
            whites, white_components = label(~metal, structure=np.ones((3, 3), dtype=int))
            border = set(np.concatenate([whites[0], whites[-1], whites[:, 0], whites[:, -1]]).tolist()) - {0}
            holes = white_components - len(border)
            boundary_edges = int(
                np.count_nonzero(metal[:, 1:] != metal[:, :-1]) + np.count_nonzero(metal[1:] != metal[:-1])
            )
            boundary_edges += int(
                sum(np.count_nonzero(edge) for edge in (metal[0], metal[-1], metal[:, 0], metal[:, -1]))
            )
            current = projects.new_project(Path(directory) / row["id"], source, row["settings"])
            current = projects.analyze_project(current["path"])
            _, folder, report = projects.active(*projects.load(current["path"]))
            contract = report["source_import"]
            mapping = contract["physical_mapping"]
            scale = mapping["mm_per_unit"]
            assert abs(scale - row["settings"]["panel_height_mm"] / row["height_px"]) < 1e-12
            assert mapping["matrix"] == [scale, 0, 0, scale, 0, 0]
            width = (
                row["settings"]["panel_width_mm"] * row["settings"]["panels"]
                + (row["settings"]["panels"] - 1) * row["settings"]["gap_mm"]
            )
            geom = read_svg(folder / contract["candidate"]["path"], width, row["settings"]["panel_height_mm"], 0.15)
            assert len(polygons(geom)) == components, (row["id"], "metal components")
            assert sum(len(g.interiors) for g in polygons(geom)) == holes, (row["id"], "holes")
            area = int(np.count_nonzero(metal)) * scale**2
            error = abs(geom.area - area)
            allowed = boundary_edges * scale**2
            assert error <= allowed + 1e-7, (row["id"], "pixel boundary area envelope")
            for point in [(0, 0), (row["width_px"], row["height_px"]), (17.25, 29.5)]:
                transformed = [point[0] * scale, point[1] * scale]
                inverse = mapping["inverse"]
                assert max(abs(transformed[i] * inverse[i * 3] + inverse[4 + i] - point[i]) for i in (0, 1)) < 1e-9
            assert [window["to_panel"][4] for window in contract["panel_windows"]] == [
                -i * (row["settings"]["panel_width_mm"] + row["settings"]["gap_mm"])
                for i in range(row["settings"]["panels"])
            ]
            if row["category"] == "triptyque":
                assert components == 1 and current["panels"][1]["metrics"]["metal_components"] == 2
            checks.append(
                {
                    "case": row["id"],
                    "binary_components": int(components),
                    "binary_holes": int(holes),
                    "pixel_metal_area_mm2": area,
                    "vector_metal_area_mm2": geom.area,
                    "area_error_mm2": error,
                    "one_pixel_boundary_envelope_mm2": allowed,
                    "scale_mm_per_pixel": scale,
                    "closed_contours": sum(p["metrics"]["closed_cut_contours"] for p in current["panels"]),
                    "passed": True,
                }
            )
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "quality.json").write_text(
        json.dumps(
            {
                "passed": True,
                "rows": checks,
                "scope": "independent binary area and digital topology, uniform physical matrices and gap offsets; one-pixel boundary area envelope, no physical manufacturing qualification",
            },
            indent=2,
        )
        + "\n"
    )
    print("Quality passed:", len(checks), "cases", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--quality-only", action="store_true")
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--sizes", type=int, nargs="+", default=[2048])
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("at least one sample")
    if args.quality_only:
        quality(Path(__file__).resolve().parents[1], args.destination)
    else:
        run(Path(__file__).resolve().parents[1], args.destination, args.samples, tuple(args.sizes))
