"""Crop-photo quality gate (mission six, Slice B).

Vision tiers previously analyzed *any* uploaded image — a near-black,
tiny, or hopelessly blurred photo went straight to a disease model whose
output was then narrated to the farmer. This module assesses the photo
itself (size, brightness, sharpness) with Pillow+numpy so the response can:

* refuse to analyze unreadable/too-dark/too-bright/too-small photos and ask
  for a retake instead of a guess, and
* warn on blurry photos even when analysis proceeds.

Thresholds are heuristics calibrated for phone photos of leaves/fields,
not a learned quality model. The raw measurements are returned alongside
the verdict so the numbers stay inspectable and tunable.
"""

from __future__ import annotations

import os
from typing import Optional

# Heuristic thresholds (0-255 brightness scale; Laplacian variance on a
# downscaled grayscale image). Deliberately conservative: the gate's job is
# to catch photos no model can use, not to judge borderline ones.
MIN_DIMENSION_PX = 200
DARK_MEAN_MAX = 25.0
BRIGHT_MEAN_MIN = 245.0
BLUR_LAPLACIAN_VAR_MIN = 60.0
_ANALYSIS_BLOCKERS = ("unreadable", "too_dark", "too_bright", "too_small")

RETAKE_ADVICE = {
    "unreadable": "The photo could not be read. Please upload a JPG/PNG photo of the crop.",
    "too_dark": "The photo is too dark to see symptoms. Retake it in daylight or with flash.",
    "too_bright": "The photo is washed out by overexposure. Retake it avoiding direct glare.",
    "too_small": "The photo is too small to identify symptoms. Upload a larger, closer photo.",
    "blurry": "The photo looks blurry; hold the phone steady and focus on the affected leaf.",
}


def laplacian_variance(gray) -> float:
    """Variance of the Laplacian of a 2-D numpy grayscale array.

    Higher = sharper. Computed directly (no OpenCV dependency) with edge
    padding so tiny images behave sanely.
    """
    import numpy as np

    g = gray.astype("float32")
    if g.size == 0 or g.ndim != 2 or min(g.shape) < 3:
        return 0.0
    padded = np.pad(g, 1, mode="edge")
    lap = (
        padded[:-2, 1:-1] + padded[2:, 1:-1]
        + padded[1:-1, :-2] + padded[1:-1, 2:]
        - 4 * padded[1:-1, 1:-1]
    )
    return float(lap.var())


def assess_image_quality(image_path: Optional[str]) -> dict:
    """Assess one uploaded crop photo. Never raises; unreadable -> verdict."""
    base = {
        "usable": False,
        "analysis_recommended": False,
        "issues": ["unreadable"],
        "width": None,
        "height": None,
        "brightness_mean": None,
        "laplacian_variance": None,
        "advice": [RETAKE_ADVICE["unreadable"]],
    }
    if not image_path or not os.path.exists(image_path):
        return base
    try:
        import numpy as np
        from PIL import Image

        with Image.open(image_path) as img:
            img.load()
            width, height = img.size
            gray = img.convert("L")
            # Downscale for speed; sharpness is scale-relative but consistent
            # across photos because every photo is judged at <=512px.
            thumb = gray.copy()
            thumb.thumbnail((512, 512))
            arr = np.asarray(thumb, dtype="float32")
        brightness = float(arr.mean()) if arr.size else 0.0
        sharpness = laplacian_variance(arr)
    except Exception:
        return base

    issues: list[str] = []
    if min(width, height) < MIN_DIMENSION_PX:
        issues.append("too_small")
    if brightness < DARK_MEAN_MAX:
        issues.append("too_dark")
    elif brightness > BRIGHT_MEAN_MIN:
        issues.append("too_bright")
    if sharpness < BLUR_LAPLACIAN_VAR_MIN:
        issues.append("blurry")

    blockers = [i for i in issues if i in _ANALYSIS_BLOCKERS]
    return {
        "usable": not issues,
        "analysis_recommended": not blockers,
        "issues": issues,
        "width": int(width),
        "height": int(height),
        "brightness_mean": round(brightness, 2),
        "laplacian_variance": round(sharpness, 2),
        "advice": [RETAKE_ADVICE[i] for i in issues],
    }
