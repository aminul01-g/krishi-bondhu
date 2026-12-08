"""Crop-photo quality gate (mission six, Slice B).

The gate must (a) refuse photos no vision model can use instead of guessing,
and (b) warn on blurry photos even when analysis proceeds. Tests generate
real images with Pillow so the measurements are genuinely exercised.
"""

import numpy as np
import pytest
from PIL import Image

from app.services.image_quality import assess_image_quality, laplacian_variance
from app.services.vision_service import VisionService


def _save(tmp_path, name, arr):
    path = tmp_path / name
    Image.fromarray(arr.astype(np.uint8)).save(str(path))
    return str(path)


@pytest.fixture()
def sharp_photo(tmp_path):
    rng = np.random.default_rng(7)
    return _save(tmp_path, "sharp.png", rng.integers(0, 256, (400, 400, 3)))


def test_sharp_bright_photo_is_usable(sharp_photo):
    q = assess_image_quality(sharp_photo)
    assert q["usable"] is True
    assert q["analysis_recommended"] is True
    assert q["issues"] == []
    assert q["width"] == 400 and q["laplacian_variance"] > 60


def test_dark_photo_blocks_analysis(tmp_path):
    path = _save(tmp_path, "dark.png", np.full((400, 400, 3), 5))
    q = assess_image_quality(path)
    assert "too_dark" in q["issues"]
    assert q["analysis_recommended"] is False
    assert q["usable"] is False


def test_solid_photo_is_blurry_but_still_analyzable(tmp_path):
    path = _save(tmp_path, "solid.png", np.full((400, 400, 3), 128))
    q = assess_image_quality(path)
    assert q["issues"] == ["blurry"]
    assert q["analysis_recommended"] is True
    assert q["usable"] is False


def test_small_photo_blocks_analysis(tmp_path):
    rng = np.random.default_rng(3)
    path = _save(tmp_path, "small.png", rng.integers(0, 256, (100, 100, 3)))
    q = assess_image_quality(path)
    assert "too_small" in q["issues"]
    assert q["analysis_recommended"] is False


def test_missing_and_corrupt_files_are_unreadable(tmp_path):
    assert assess_image_quality(str(tmp_path / "nope.png"))["issues"] == ["unreadable"]
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"not a png")
    q = assess_image_quality(str(bad))
    assert q["issues"] == ["unreadable"]
    assert q["analysis_recommended"] is False


def test_laplacian_variance_orders_sharp_above_flat():
    flat = np.full((50, 50), 128.0)
    rng = np.random.default_rng(1)
    noisy = rng.integers(0, 256, (50, 50)).astype("float32")
    assert laplacian_variance(flat) == 0.0
    assert laplacian_variance(noisy) > 1000


def test_structured_gate_refuses_dark_photo_without_model_guess(tmp_path):
    path = _save(tmp_path, "dark2.png", np.full((400, 400, 3), 4))
    out = VisionService().analyze_image_structured(path, "disease")
    assert out["analysis_recommended"] is False
    assert "No diagnosis was made from this photo" in out["findings"]
    assert out["quality"]["usable"] is False


def test_structured_gate_warns_on_blurry_photo(tmp_path):
    path = _save(tmp_path, "blur.png", np.full((400, 400, 3), 128))
    out = VisionService().analyze_image_structured(path, "disease")
    assert out["analysis_recommended"] is True
    assert out["findings"].startswith("⚠️ Photo quality warning")
    # analyze_image (legacy string API) carries the same warning
    assert VisionService().analyze_image(path, "disease").startswith("⚠️ Photo quality warning")


def test_structured_gate_on_missing_file():
    out = VisionService().analyze_image_structured("/nonexistent/x.png", "disease")
    assert out["analysis_recommended"] is False
    assert out["quality"]["issues"] == ["unreadable"]
