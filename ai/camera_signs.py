"""Recover round keep-right signs with visible arrow shapes in camera frames."""

from functools import lru_cache

import cv2
import numpy as np
from PIL import Image

from app import Box, Detection, box_iou, sign_image

from .photo_signs import scene_pixels

KEEP_RIGHT = "R.302a"
KEEP_RIGHT_NAME = "Hướng phải đi vòng chướng ngại vật về bên phải"
FACE_SIZE = 48
axis = (np.arange(FACE_SIZE) + .5) * (2 / FACE_SIZE) - 1
radius = axis[:, None] ** 2 + axis[None, :] ** 2
ARROW_AREA = radius < .82 ** 2
BLUE_RIM = (radius > .72 ** 2) & (radius < .95 ** 2)
KEEP_RIGHT_ANGLES = range(-159, -110, 6)
ARROW_FORMS = ("up", "keep")
ARROW_SCALES = (.82, .96, 1.10)


@lru_cache(maxsize=1)
def arrow_templates() -> tuple[np.ndarray, np.ndarray]:
    masks = []
    angles = [*KEEP_RIGHT_ANGLES, *range(111, 160, 6)]
    for direction in (-90, 0, 90, 180):
        angles.extend((direction - 6, direction, direction + 6))
    for angle in angles:
        for form in ARROW_FORMS:
            for scale in ARROW_SCALES:
                with sign_image(form, scale, angle) as reference:
                    with reference.resize((FACE_SIZE, FACE_SIZE), Image.Resampling.BILINEAR) as small:
                        masks.append((np.asarray(small)[:, :, :3].min(axis=2) > 175) & ARROW_AREA)
    templates = np.asarray(masks)
    return templates, templates.sum(axis=(1, 2))


def blue_pixels(pixels: np.ndarray) -> np.ndarray:
    red, green, blue = pixels.astype(np.int16, copy=False).transpose(2, 0, 1)
    return (blue >= 70) & (red <= .56 * blue) & (blue >= .84 * green)


def keep_right_detections(image: Image.Image, threshold: float,
                          existing: list[Box]) -> list[Detection]:
    pixels, scale_x, scale_y = scene_pixels(image)
    mask = blue_pixels(pixels).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    detections = []
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        left, top, width, height = cv2.boundingRect(contour)
        if min(width, height) < 18 or not .68 <= width / height <= 1.40:
            continue
        if not .61 <= cv2.contourArea(contour) / (width * height) <= .88:
            continue
        box = (round(left * scale_x), round(top * scale_y),
               round((left + width) * scale_x), round((top + height) * scale_y))
        if any(box_iou(box, known) >= .45 for known in existing):
            continue
        face = cv2.resize(pixels[top:top + height, left:left + width], (FACE_SIZE, FACE_SIZE))
        blue = blue_pixels(face)
        if blue[BLUE_RIM].mean() < .74:
            continue
        dimmest = face.min(axis=2)
        ink = (dimmest >= max(112, float(np.median(dimmest[blue])) + 26)) & (
            dimmest >= .70 * face.max(axis=2)) & ARROW_AREA
        templates, areas = arrow_templates()
        scores = 2 * (templates & ink).sum(axis=(1, 2)) / (areas + ink.sum())
        target_count = len(KEEP_RIGHT_ANGLES) * len(ARROW_FORMS) * len(ARROW_SCALES)
        keep_right, other = np.split(scores, [target_count])
        score = float(keep_right.max())
        if score >= max(threshold, .73) and score - other.max() >= .10:
            detections.append(Detection(KEEP_RIGHT, KEEP_RIGHT_NAME, score, box))
    return detections
