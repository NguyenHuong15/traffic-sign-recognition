"""Validate visible sign faces and detect STOP signs in still images."""

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from app import Box


STOP_CODE = "R.122"
STOP_NAME = "Dừng lại"
STOP_WEIGHTS = Path(__file__).with_name("weights") / "coco-yolov8n.onnx"
TURN_CODES = {"P.123a", "P.123b"}
FACE_SIZE = 64
_face_axis = np.linspace(-1, 1, FACE_SIZE)
INNER_CIRCLE = _face_axis[:, None] ** 2 + _face_axis[None, :] ** 2 < .66 ** 2


@lru_cache(maxsize=1)
def get_stop_detector():
    from app import YoloDetector

    return YoloDetector(STOP_WEIGHTS, {})


def face_channels(image: Image.Image, box: Box) -> np.ndarray:
    with image.crop(box) as crop:
        with crop.resize((FACE_SIZE, FACE_SIZE), Image.Resampling.BILINEAR) as face:
            return np.asarray(face, dtype=np.int16).transpose(2, 0, 1)


def has_stop_face(image: Image.Image, box: Box) -> bool:
    red, green, blue = face_channels(image, box)
    red_face = (red > 65) & (red > 1.38 * green) & (red > 1.29 * blue)
    if red_face[13:51, 10:54].mean() < .55:
        return False

    # STOP has several light letter strokes. A no-entry sign has a single light bar.
    letters = np.stack((red, green, blue))[:, 18:46, 8:56]
    lightest = letters.max(axis=0)
    darkest = letters.min(axis=0)
    light_ink = (darkest >= 120) & (darkest > .67 * lightest)
    ink_columns = (light_ink.sum(axis=0) >= 3).astype(np.int8)
    return np.count_nonzero(np.diff(ink_columns, prepend=0) == 1) >= 3


def has_incompatible_face(image: Image.Image, code: str, box: Box) -> bool:
    warning = code.startswith("W.")
    if not warning and code not in TURN_CODES:
        return False
    left, top, right, bottom = box
    if min(right - left, bottom - top) < 18:
        return False

    channels = face_channels(image, box)
    if warning:
        red, green, blue = channels[:, 26:49, 21:43]
        yellow = (red > 105) & (green > 65) & (red > 1.38 * blue) & (green > 1.2 * blue) & (green > .5 * red)
        dark = red + green + blue < 330
        return yellow.mean() >= .94 and dark.mean() <= .04

    # A clear, wide silhouette without a vertical stem cannot be a turning arrow.
    value_range = channels.max(axis=0) - channels.min(axis=0)
    ink = (channels.mean(axis=0) < 115) & (value_range < 80) & INNER_CIRCLE
    pixels = np.argwhere(ink)
    if len(pixels) < 80:
        return False
    height, width = np.ptp(pixels, axis=0)
    return width >= 25 and height <= .55 * width
