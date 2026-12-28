"""Flux-inspired area-preserving threshold calibration for raster AI retouch reinsertion."""

import numpy as np
import pytest
from PIL import Image, ImageFilter

from oxypanel import ai_retouch, conformance, projects
from oxypanel.model import InputError


def _panel_project(tmp_path):
    source = tmp_path / "source.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">'
        '<path fill-rule="evenodd" d="M0 0H200V200H0Z M30 30H80V170H30Z M120 30H170V170H120Z"/>'
        "</svg>"
    )
    root = tmp_path / "project"
    projects.new_project(root, source, {"panel_width_mm": 200, "panel_height_mm": 200})
    projects.analyze_project(root)
    return root


def test_threshold_for_metal_share_hits_target_on_gradient_and_prefers_otsu_on_binary():
    grad = np.tile(np.arange(256, dtype=np.uint8), (16, 1))
    level = conformance.threshold_for_metal_share(grad, 0.35, black_is_metal=True, prefer=128)
    actual = float((grad <= level).mean())
    assert abs(actual - 0.35) <= 0.005

    # Clean binary 0/255 image: every threshold in [8..247] has exact same share, so prefer=otsu wins.
    binary = np.where(np.arange(100) < 60, 0, 255).astype(np.uint8)[None, :]
    assert conformance.threshold_for_metal_share(binary, 0.60, black_is_metal=True, prefer=127) == 127


def test_ai_retouch_calibrates_gamma_shifted_png_and_still_rejects_inverted_polarity(tmp_path):
    root = _panel_project(tmp_path)
    # Build a synthetic retouch PNG: same two holes, plus a bridge across the right hole inside [110, 80, 70, 40],
    # then blur + apply gamma/brightness shift to simulate diffusion-model edge haloing.
    w, h = 400, 400
    arr = np.zeros((h, w), dtype=np.uint8)  # black = metal
    # Left hole: x in [60..160], y in [60..340]
    arr[60:340, 60:160] = 255
    # Right hole: x in [240..340], y in [60..340], bridged at y in [185..215] inside zone
    arr[60:185, 240:340] = 255
    arr[215:340, 240:340] = 255
    img = Image.fromarray(arr, mode="L").filter(ImageFilter.GaussianBlur(radius=3.5))
    # Gamma shift darkens mid-grays, making Otsu drift away from the original metal share.
    shifted = np.clip(((np.asarray(img, dtype=float) / 255.0) ** 2.2) * 255.0, 0, 255).astype(np.uint8)
    png_path = tmp_path / "retouch-gamma.png"
    Image.fromarray(shifted, mode="L").save(png_path)

    otsu_level = conformance._otsu(shifted)
    proposal = ai_retouch.propose_ai_retouch(
        root,
        1,
        png_path,
        [110, 80, 70, 40],
        provider="manual",
        threshold=None,
        black_is_metal=True,
    )
    calibrated_level = proposal["retouch_archive"]["tracing_threshold"]
    assert calibrated_level != otsu_level
    # Calibrated threshold keeps outside drift tiny compared to uncalibrated Otsu.
    assert proposal["retouch_archive"]["discarded_outside_drift_mm2"] < 400.0

    # Explicit threshold is respected verbatim.
    explicit = ai_retouch.propose_ai_retouch(
        root,
        1,
        png_path,
        [110, 80, 70, 40],
        provider="manual",
        threshold=128,
        black_is_metal=True,
    )
    assert explicit["retouch_archive"]["tracing_threshold"] == 128

    # Inverted polarity MUST STILL fail closed (calibration guard never masks polarity errors).
    inv_path = tmp_path / "retouch-inverted.png"
    Image.fromarray(255 - arr, mode="L").save(inv_path)
    with pytest.raises(InputError) as exc_info:
        ai_retouch.propose_ai_retouch(
            root,
            1,
            inv_path,
            [110, 80, 70, 40],
            provider="manual",
            threshold=None,
            black_is_metal=True,
        )
    assert exc_info.value.code == "ai_retouch_inverted"
