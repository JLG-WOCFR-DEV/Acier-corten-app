"""Real VTracer positives; declared fault children for resource and signal tests."""

from dataclasses import asdict, replace
import importlib.metadata
import json
import os
import signal
import subprocess
import sys
import time

from PIL import Image, ImageDraw
import pytest
from shapely.geometry import Point

from oxypanel import projects, raster
from oxypanel.mechanical_case import file_digest
from oxypanel.model import InputError
from oxypanel.svg import read_svg


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "source.png"
    with Image.new("RGB", (40, 80), "white") as image:
        drawing = ImageDraw.Draw(image)
        drawing.rectangle((2, 2, 37, 77), fill="black")
        drawing.rectangle((10, 20, 29, 59), fill="white")
        image.save(path)
    return path


def clean_outputs(target):
    assert not any(p.exists() for p in raster._outputs(target).values())
    assert not list(target.parent.glob(".vectorization-*"))


def fault_child(monkeypatch, script):
    """Replace only the native child command, retaining the real parent adapter."""
    real = subprocess.Popen
    children = []

    def spawn(command, **kwargs):
        child = real([sys.executable, "-I", "-u", "-c", script, command[6]], **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr(raster.subprocess, "Popen", spawn)
    return children


@pytest.mark.parametrize("black", [True, False])
def test_real_isolated_engine_receipt_and_canonical_svg(source, tmp_path, monkeypatch, black):
    real = subprocess.Popen
    children = []

    def observe(*args, **kwargs):
        child = real(*args, **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr(raster.subprocess, "Popen", observe)
    target = tmp_path / "converted.svg"
    original = source.read_bytes()
    receipt = raster.vectorize(source, target, black_is_metal=black)
    assert len(children) == 1 and children[0].pid != os.getpid() and children[0].poll() == 0
    assert receipt["version"] == importlib.metadata.version("vtracer") == "0.6.15"
    assert receipt["limits"] == asdict(raster.DEFAULT_LIMITS)
    assert receipt["source_sha256"] == file_digest(source)
    assert receipt["normalization"]["passed"] is True
    geometry = read_svg(target, 40, 80, 0.001)
    assert geometry.is_valid and not geometry.is_empty
    if black:
        assert receipt["normalization"]["holes"] == 1
    assert 'width="40px"' in target.read_text()
    for name, path in raster._outputs(target).items():
        assert receipt["artifacts"][name] == {
            "path": path.name,
            "sha256": file_digest(path),
            "bytes": path.stat().st_size,
        }
    assert original == source.read_bytes()
    assert not list(tmp_path.glob(".vectorization-*"))


def test_positionals_match_pinned_native_signature(monkeypatch, source, tmp_path):
    import vtracer

    captured = []
    monkeypatch.setattr(vtracer, "convert_image_to_svg_py", lambda *args, **kwargs: captured.append((args, kwargs)))
    raster.positional_vtracer(source, tmp_path / "output.svg")
    assert captured == [
        ((str(source), str(tmp_path / "output.svg"), "binary", "stacked", "polygon", 0, 6, 16, 60, 4.0, 10, 45, 5), {})
    ]
    monkeypatch.setattr(importlib.metadata, "version", lambda _: "99.0.0")
    with pytest.raises(InputError) as error:
        raster.positional_vtracer(source, tmp_path / "other.svg")
    assert error.value.code == "vectorization_version"
    assert len(captured) == 1


@pytest.mark.parametrize("threshold,black", [(True, True), (0, True), (255, True), (128.5, True), (128, 1)])
def test_invalid_parameters_do_not_start_child(source, tmp_path, monkeypatch, threshold, black):
    monkeypatch.setattr(raster.subprocess, "Popen", lambda *a, **k: pytest.fail("child started"))
    with pytest.raises(InputError) as error:
        raster.vectorize(source, tmp_path / "out.svg", threshold, black)
    assert error.value.code == "schema"
    clean_outputs(tmp_path / "out.svg")


@pytest.mark.parametrize("limit", ["max_pixels", "max_dimension", "max_input_bytes"])
def test_header_caps_precede_pixel_loading_and_child_spawn(source, tmp_path, monkeypatch, limit):
    limits = replace(raster.DEFAULT_LIMITS, **{limit: 1})
    monkeypatch.setattr(raster.ImageOps, "exif_transpose", lambda *a, **k: pytest.fail("pixels loaded"))
    monkeypatch.setattr(raster.subprocess, "Popen", lambda *a, **k: pytest.fail("child started"))
    with pytest.raises(InputError) as error:
        raster.vectorize(source, tmp_path / "out.svg", limits=limits)
    assert error.value.code == "raster_limit"
    clean_outputs(tmp_path / "out.svg")


@pytest.mark.parametrize("kind", ["broken", "gif", "animated_png", "truncated"])
def test_invalid_inputs_never_publish(tmp_path, kind):
    source = tmp_path / "source.png"
    if kind == "broken":
        source.write_bytes(b"not a picture")
    else:
        with Image.new("RGB", (40, 80), "black") as image:
            if kind == "animated_png":
                image.save(source, save_all=True, append_images=[Image.new("RGB", image.size, "white")])
            else:
                image.save(source, format="GIF" if kind == "gif" else "PNG")
        if kind == "truncated":
            source.write_bytes(source.read_bytes()[:50])
    with pytest.raises(InputError) as error:
        raster.vectorize(source, tmp_path / "out.svg")
    assert error.value.code == "raster_invalid"
    clean_outputs(tmp_path / "out.svg")


@pytest.mark.parametrize(
    "body",
    [
        "<script>bad()</script>",
        '<path d="M0 0L40 0" stroke="black"/>',
        '<path d="M0 0L40 0L0 80Z" transform="scale(2)"/>',
        '<path d="not a path"/>',
    ],
)
def test_unsupported_native_svg_refused_before_publication(tmp_path, body):
    raw = tmp_path / "raw.svg"
    raw.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 80">{body}</svg>')
    with pytest.raises(InputError) as error:
        raster._normalize_svg(raw, tmp_path / "normal.svg", 40, 80, raster.DEFAULT_LIMITS)
    assert error.value.code == "vectorization_output"


def test_blank_image_is_explicit_empty_geometry_not_a_fake_contour(tmp_path):
    source = tmp_path / "blank.png"
    Image.new("RGB", (40, 80), "white").save(source)
    target = tmp_path / "blank.svg"
    receipt = raster.vectorize(source, target)
    assert receipt["normalization"]["components"] == 0
    assert read_svg(target, 40, 80, 0.001).is_empty


@pytest.mark.parametrize('point', [(10, 20), (0, 0), (39, 79)])
def test_single_pixel_is_recovered_only_from_the_real_mask(tmp_path, point):
    source = tmp_path / 'single.png'
    image = Image.new('RGB', (40, 80), 'white')
    image.putpixel(point, (0, 0, 0))
    image.save(source)
    target = tmp_path / 'single.svg'
    receipt = raster.vectorize(source, target)
    geometry = read_svg(target, 40, 80, .001)
    assert geometry.area == 1 and geometry.bounds == (*point, point[0] + 1, point[1] + 1)
    assert receipt['normalization']['isolated_pixels_recovered'] == 1
    assert 'M0,0 Z' in target.with_suffix('.raw.svg').read_text()
    assert not list(tmp_path.glob('*.normalization.svg'))


@pytest.mark.parametrize('black_pixels', [[], [(10, 20), (11, 21)]])
def test_degenerate_path_without_matching_isolated_mask_pixel_is_refused(tmp_path, black_pixels):
    mask = tmp_path / 'mask.png'
    image = Image.new('1', (40, 80), 1)
    for point in black_pixels:
        image.putpixel(point, 0)
    image.save(mask)
    raw = tmp_path / 'raw.svg'
    raw.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="80">'
                   '<path d="M0,0 Z " fill="#000000" transform="translate(10,20)"/></svg>')
    with pytest.raises(InputError) as error:
        raster._normalize_svg(raw, tmp_path / 'normal.svg', 40, 80, raster.DEFAULT_LIMITS, mask)
    assert error.value.code == 'vectorization_output'


def test_real_child_threshold_boundary(source, tmp_path):
    values = ([127] * 10 + [128] * 10 + [129] * 10 + [255] * 10) * 20
    with Image.new("L", (40, 20)) as image:
        image.putdata(values)
        image.save(source)
    target = tmp_path / "threshold.svg"
    raster.vectorize(source, target, 128)
    with Image.open(target.with_suffix(".binary.png")) as mask:
        assert list(mask.get_flattened_data()) == ([0] * 10 + [255] * 30) * 20


def test_timeout_kills_and_reaps_owned_child_and_removes_partial_files(source, tmp_path, monkeypatch):
    children = fault_child(
        monkeypatch,
        'import sys,time; from pathlib import Path; Path(sys.argv[1]).write_text("partial"); time.sleep(30)',
    )
    target = tmp_path / "out.svg"
    with pytest.raises(InputError) as error:
        raster.vectorize(source, target, limits=replace(raster.DEFAULT_LIMITS, timeout_seconds=0.2))
    assert error.value.code == "vectorization_timeout"
    assert len(children) == 1 and children[0].poll() is not None
    clean_outputs(target)


def test_cancellation_during_spawn_reaps_child(source, tmp_path, monkeypatch):
    real = subprocess.Popen
    children = []
    previous = signal.signal(signal.SIGINT, signal.default_int_handler)

    def spawn(command, **kwargs):
        child = real([sys.executable, "-I", "-c", "import time; time.sleep(30)"], **kwargs)
        children.append(child)
        os.kill(os.getpid(), signal.SIGINT)
        return child

    monkeypatch.setattr(raster.subprocess, "Popen", spawn)
    try:
        with pytest.raises(KeyboardInterrupt):
            raster.vectorize(source, tmp_path / "out.svg")
        assert children[0].poll() is not None
        assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
        clean_outputs(tmp_path / "out.svg")
    finally:
        signal.signal(signal.SIGINT, previous)


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_excessive_child_logs_are_refused_even_when_child_exits(source, tmp_path, monkeypatch, stream):
    children = fault_child(monkeypatch, f'import sys; sys.{stream}.write("x"*70000)')
    with pytest.raises(InputError) as error:
        raster.vectorize(source, tmp_path / "out.svg")
    assert error.value.code == "vectorization_protocol"
    assert children[0].poll() is not None
    clean_outputs(tmp_path / "out.svg")


def test_a_trace_replaced_while_it_is_watched_is_not_an_error(tmp_path, monkeypatch):
    trace = tmp_path / "output.raw.svg"
    trace.write_text("x" * 2048)
    assert raster._oversized(trace, replace(raster.DEFAULT_LIMITS, max_output_bytes=1024))
    trace.unlink()
    # The clean-up of a mask removed the trace just after it had been seen.
    monkeypatch.setattr(type(trace), "exists", lambda *_args, **_kwargs: True)
    assert not raster._oversized(trace, raster.DEFAULT_LIMITS)


def test_excessive_native_output_rejected(source, tmp_path, monkeypatch):
    children = fault_child(
        monkeypatch, 'import sys,time; from pathlib import Path; Path(sys.argv[1]).write_text("x"*2048); time.sleep(30)'
    )
    with pytest.raises(InputError) as error:
        raster.vectorize(source, tmp_path / "out.svg", limits=replace(raster.DEFAULT_LIMITS, max_output_bytes=1024))
    assert error.value.code == "vectorization_output"
    assert children[0].poll() is not None
    clean_outputs(tmp_path / "out.svg")


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r.update(version="99"),
        lambda r: r.update(source_sha256="0" * 64),
        lambda r: r.update(orientation=6),
        lambda r: r["parameters"].update(mode="spline"),
        lambda r: r["normalization"].update(passed=False),
        lambda r: r["normalization"].update(boundary_deviation_px=float("nan")),
        lambda r: r["artifacts"]["svg"].update(sha256="0" * 64),
    ],
)
def test_inconsistent_receipt_is_never_accepted(source, tmp_path, change):
    paths = raster._outputs(tmp_path / "stage.svg")
    receipt = raster._vectorize(source, paths["svg"])
    change(receipt)
    event = json.dumps({"event": "result", "data": receipt})
    with pytest.raises(InputError) as error:
        raster._decode_result(
            event,
            subprocess.CompletedProcess([], 0),
            paths,
            file_digest(source),
            raster.image_metadata(source),
            128,
            True,
            raster.DEFAULT_LIMITS,
        )
    assert error.value.code == "vectorization_protocol"


@pytest.mark.parametrize("interrupt", [False, True])
def test_publication_races_remove_only_owned_files(source, tmp_path, monkeypatch, interrupt):
    real = os.link
    target = tmp_path / "out.svg"

    def link(staged, output):
        real(staged, output)
        if output == target:
            if interrupt:
                raise KeyboardInterrupt
            target.with_suffix(".raw.svg").write_text("foreign file")

    monkeypatch.setattr(raster.os, "link", link)
    with pytest.raises(KeyboardInterrupt if interrupt else FileExistsError):
        raster.vectorize(source, target)
    assert not target.exists()
    assert not list(tmp_path.glob(".vectorization-*"))
    if interrupt:
        clean_outputs(target)
    else:
        assert target.with_suffix(".raw.svg").read_text() == "foreign file"


def test_actual_worker_sigint_returns_only_cancelled_with_owned_child_reaped(source, tmp_path):
    root = tmp_path / "project"
    projects.new_project(root, source, settings={"panel_width_mm": 100, "panel_height_mm": 200})
    pidfile = tmp_path / "owned-pid"
    driver = tmp_path / "controlled-worker.py"
    driver.write_text("""import subprocess,sys
from pathlib import Path
from oxypanel import raster,desktop_worker
real=subprocess.Popen
def spawn(command,**kwargs):
    child=real([sys.executable,'-I','-c','import time; time.sleep(30)'],**kwargs)
    Path(sys.argv[1]).write_text(str(child.pid))
    return child
raster.subprocess.Popen=spawn
raise SystemExit(desktop_worker.main())
""")
    child = subprocess.Popen(
        [sys.executable, "-I", str(driver), str(pidfile)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        child.stdin.write(json.dumps({"operation": "analyze", "path": str(root)}) + "\n")
        child.stdin.flush()
        deadline = time.monotonic() + 5
        while not pidfile.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert pidfile.exists(), "controlled vectorization child did not start"
        child.send_signal(signal.SIGINT)
        output, stderr = child.communicate(timeout=5)
        events = [json.loads(line) for line in output.splitlines()]
        assert child.returncode == 130, stderr
        assert not any(event["event"] == "result" for event in events)
        assert events[-1]["data"]["code"] == "cancelled"
        with pytest.raises(ProcessLookupError):
            os.kill(int(pidfile.read_text()), 0)
        reopened = projects.snapshot(root)
        assert reopened["project"]["active_revision"] is None
        assert reopened["project"]["dirty"] is True
        assert not list(root.rglob("traced*"))
        assert not list(root.rglob(".vectorization-*"))
    finally:
        if child.poll() is None:
            child.kill()
            child.communicate(timeout=5)


def corner_contacts(path):
    """A frame whose metal and voids touch by corners only, as anti-aliased or compressed images do."""
    with Image.new("RGB", (60, 90), "black") as image:
        drawing = ImageDraw.Draw(image)
        drawing.rectangle((10, 10, 29, 39), fill="white")
        drawing.rectangle((30, 40, 49, 79), fill="white")
        for point in ((12, 12), (13, 13), (14, 12), (40, 60), (41, 61)):
            image.putpixel(point, (0, 0, 0))
        image.save(path)
    return path


def test_refused_mask_is_repaired_only_on_request_and_says_how_much(tmp_path):
    source = corner_contacts(tmp_path / "contacts.png")
    original = source.read_bytes()
    with pytest.raises(InputError) as error:
        raster.vectorize(source, tmp_path / "exact.svg")
    assert error.value.code == "vectorization_output"
    clean_outputs(tmp_path / "exact.svg")

    target = tmp_path / "repaired.svg"
    receipt = raster.vectorize(source, target, repair=True)
    # The lightest step is enough: specks go, and the metal joins where two voids met by a corner.
    assert receipt["mask_repair"] == {
        **raster.MASK_REPAIRS[0], "metal_added_px": 2, "metal_removed_px": 5,
    }
    geometry = read_svg(target, 60, 90, 0.001)
    assert geometry.is_valid and receipt["normalization"]["holes"] == 2
    # The archived mask is the one that was traced, so the inspector shows what really became metal.
    with Image.open(target.with_suffix(".binary.png")) as mask:
        assert geometry.area == pytest.approx(mask.convert("L").histogram()[0], abs=3)
    assert source.read_bytes() == original
    assert not list(tmp_path.glob(".vectorization-*"))


def test_image_read_exactly_is_never_repaired(source, tmp_path):
    exact = raster.vectorize(source, tmp_path / "exact.svg")
    allowed = raster.vectorize(source, tmp_path / "allowed.svg", repair=True)
    assert "mask_repair" not in allowed
    assert {k: v["sha256"] for k, v in exact["artifacts"].items()} == {
        k: v["sha256"] for k, v in allowed["artifacts"].items()
    }


def test_repair_that_would_erase_all_metal_keeps_the_refusal(tmp_path):
    source = tmp_path / "dust.png"
    with Image.new("RGB", (40, 80), "white") as image:
        for point in ((10, 20), (11, 21), (12, 20)):
            image.putpixel(point, (0, 0, 0))
        image.save(source)
    with pytest.raises(InputError) as error:
        raster.vectorize(source, tmp_path / "out.svg", repair=True)
    assert error.value.code == "vectorization_output"
    clean_outputs(tmp_path / "out.svg")


def test_finer_grid_keeps_thin_metal_that_smoothing_would_erase(tmp_path, monkeypatch):
    """When the first step fails, the drawing is traced on a finer grid, still in image pixels."""
    source = corner_contacts(tmp_path / "contacts.png")
    with Image.open(source) as image:
        ImageDraw.Draw(image).line((14, 25, 25, 25), fill="black")  # one pixel of metal in a void
        ImageDraw.Draw(image).line((20, 11, 20, 38), fill="black")
        image.save(source)
    monkeypatch.setattr(raster, "MASK_REPAIRS", raster.MASK_REPAIRS[1:])
    target = tmp_path / "finer.svg"
    receipt = raster._vectorize(source, target, repair=True)
    assert receipt["mask_repair"]["scale"] == 2 and receipt["mask_repair"]["smoothing_px"] == 0
    assert (receipt["width_px"], receipt["height_px"]) == (60, 90)
    with Image.open(target.with_suffix(".binary.png")) as mask:
        assert mask.size == (120, 180)
    geometry = read_svg(target, 60, 90, 0.001)
    assert geometry.bounds == pytest.approx((0, 0, 60, 90))
    assert geometry.intersects(Point(20.5, 32)) and geometry.intersects(Point(16, 25.5))


@pytest.mark.parametrize("step", raster.MASK_REPAIRS)
def test_repair_leaves_no_corner_contact_and_keeps_details_of_the_announced_width(step):
    import numpy as np

    noise = np.random.default_rng(7).random((200, 160)) < 0.5
    repaired = raster.repair_mask(noise, step["smoothing_px"], step["fragment_px"] * step["scale"] ** 2)
    a, b, c, d = repaired[:-1, :-1], repaired[:-1, 1:], repaired[1:, :-1], repaired[1:, 1:]
    assert not ((a & d & ~b & ~c) | (b & c & ~a & ~d)).any()
    # A stroke of detail_px image pixels, metal or void, keeps its full width on the traced grid.
    width = step["detail_px"] * step["scale"]
    for value in (True, False):
        strokes = np.full((60, 60), not value)
        strokes[10:50, 20 : 20 + width] = value
        strokes[30 : 30 + width, 5:55] = value
        kept = raster.repair_mask(strokes, step["smoothing_px"], step["fragment_px"] * step["scale"] ** 2)
        assert (kept[15:25, 20 : 20 + width] == value).all()
        assert (kept[30 : 30 + width, 30:50] == value).all()


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r["mask_repair"].update(smoothing_px=4),
        lambda r: r["mask_repair"].update(metal_added_px=-1),
        lambda r: r["mask_repair"].update(scale=4),
        lambda r: r["mask_repair"].pop("detail_px"),
        lambda r: None,  # an unrequested repair is refused even when well formed
    ],
)
def test_inconsistent_or_unrequested_repair_is_refused(tmp_path, change):
    source = corner_contacts(tmp_path / "contacts.png")
    paths = raster._outputs(tmp_path / "stage.svg")
    receipt = raster._vectorize(source, paths["svg"], repair=True)
    before = json.dumps(receipt)
    change(receipt)
    with pytest.raises(InputError) as error:
        raster._decode_result(
            json.dumps({"event": "result", "data": receipt}),
            subprocess.CompletedProcess([], 0),
            paths,
            file_digest(source),
            raster.image_metadata(source),
            128,
            True,
            raster.DEFAULT_LIMITS,
            json.dumps(receipt) != before,
        )
    assert error.value.code == "vectorization_protocol"


def test_webp_goes_through_the_whole_import_and_animation_is_refused(source, tmp_path):
    webp = tmp_path / "vendor.webp"
    with Image.open(source) as image:
        image.save(webp, lossless=True)
        moving = tmp_path / "moving.webp"
        image.save(moving, save_all=True, append_images=[Image.new("RGB", image.size, "white")])
    root = tmp_path / "webp-project"
    projects.new_project(root, webp, settings={"panel_width_mm": 100, "panel_height_mm": 200})
    result = projects.analyze_project(root)
    assert result["source_import"]["contract"]["input_metadata"]["format"] == "raster"
    assert result["original_image"].startswith("data:image/png;base64,")
    with pytest.raises(InputError) as error:
        raster.image_metadata(moving)
    assert error.value.code == "raster_invalid"
