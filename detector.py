from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, UnidentifiedImageError

from image_utils import prepare_image
from signs import SIGNS, font, sign_image


Box = tuple[int, int, int, int]
BOX_COLOR = "#ffd45f"
IMAGE_FORMATS = ("JPEG", "PNG", "WEBP", "BMP")


@dataclass(frozen=True)
class Detection:
    code: str
    name: str
    score: float
    box: Box


def load_image(path: Path) -> Image.Image:
    try:
        with Image.open(path, formats=IMAGE_FORMATS) as image:
            if image.width * image.height > 32_000_000:
                raise ValueError("Ảnh vượt quá giới hạn 32 megapixel.")
            return prepare_image(image)
    except Image.DecompressionBombError as error:
        raise ValueError("Ảnh vượt quá giới hạn 32 megapixel.") from error
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("Không đọc được ảnh JPG, PNG, WEBP hoặc BMP.") from error


def draw_detections(image: Image.Image, detections: list[Detection]) -> Image.Image:
    result = image.copy()
    draw = ImageDraw.Draw(result)
    line = max(2, min(image.size) // 250)
    typeface = font(max(11, min(30, min(image.size) // 33)))
    for index, detection in enumerate(detections, start=1):
        left, top, right, bottom = detection.box
        draw.rectangle((left, top, right - 1, bottom - 1), outline=BOX_COLOR, width=line)
        text = f"{index}  {detection.code}  {detection.score:.0%}"
        label_width = round(draw.textlength(text, font=typeface)) + 12
        label_height = typeface.size + 8
        label_left = max(0, min(left, image.width - label_width))
        label_top = top - label_height if top >= label_height else top
        draw.rectangle((label_left, label_top, label_left + label_width, label_top + label_height),
                       fill=BOX_COLOR)
        draw.text((label_left + 6, label_top + label_height / 2), text,
                  font=typeface, anchor="lm", fill="#1b242c")
    return result


def color_masks(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    red, green, blue = rgb.astype(np.int16).transpose(2, 0, 1)
    red_mask = (red > 62) & (red - green > 25) & (red - blue > 19) & (red > green * 1.28)
    blue_mask = (blue > 62) & (blue - red > 24) & (blue - green > 15) & (blue > red * 1.25)
    return red_mask, blue_mask


def component_bounds(mask: np.ndarray) -> list[tuple[int, Box]]:
    """Join adjacent runs of colored pixels, using eight-way connectivity."""
    transitions = np.diff(mask, axis=1, prepend=False, append=False)
    runs: list[tuple[int, int, int]] = []
    parents: list[int] = []
    previous: list[int] = []

    def root(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for y, row in enumerate(transitions):
        current = []
        neighbor = 0
        for start, end in np.flatnonzero(row).reshape(-1, 2).tolist():
            index = len(runs)
            runs.append((start, end, y))
            parents.append(index)
            current.append(index)
            while neighbor < len(previous) and runs[previous[neighbor]][1] < start:
                neighbor += 1
            for other in range(neighbor, len(previous)):
                adjacent = previous[other]
                if runs[adjacent][0] > end:
                    break
                parents[root(index)] = root(adjacent)
        previous = current

    bounds: dict[int, tuple[int, Box]] = {}
    for index, (start, end, y) in enumerate(runs):
        component = root(index)
        if component in bounds:
            area, (left, top, right, _) = bounds[component]
            bounds[component] = (area + end - start, (min(left, start), top, max(right, end), y + 1))
        else:
            bounds[component] = (end - start, (start, y, end, y + 1))
    return list(bounds.values())


PATCH_SIZE = 48
coordinates = (np.arange(PATCH_SIZE) + 0.5) / PATCH_SIZE * 2 - 1
radius_squared = coordinates[:, None] ** 2 + coordinates[None, :] ** 2
FACE = radius_squared < 0.90 ** 2
CENTER = radius_squared < 0.69 ** 2
FACE_WEIGHTS = np.where(CENTER[FACE], 2.5, 1.0)
LEADING_DIGIT = np.where(np.broadcast_to(coordinates, CENTER.shape)[CENTER] < 0, 3, 1)
RED, BLUE, PALE, DARK = 1, 2, 3, 4


def describe_patch(image: Image.Image) -> np.ndarray:
    rgb = np.asarray(image.resize((PATCH_SIZE, PATCH_SIZE), Image.Resampling.BILINEAR))
    red_mask, blue_mask = color_masks(rgb)
    low, high = np.min(rgb, axis=2), np.max(rgb, axis=2)
    luma = np.mean(rgb, axis=2)
    pale = (low > 75) & (low > high * 0.70)
    dark = luma < min(115, np.percentile(luma[CENTER], 85) * 0.58)
    return np.select((red_mask, blue_mask, dark, pale), (RED, BLUE, DARK, PALE))


@lru_cache(maxsize=1)
def reference_bank() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    patches, ink_colors, sign_indices = [], [], []
    for index, sign in enumerate(SIGNS):
        if sign.symbol == "cross":
            ink = RED
        elif sign.symbol.isdecimal():
            ink = DARK
        else:
            ink = PALE
        for scale in (0.86, 0.96, 1.06):
            for turn in (-10, -5, 0, 5, 10):
                for narrow in ((False, True) if sign.symbol.isdecimal() else (False,)):
                    patch = sign_image(sign.symbol, scale, turn, narrow).convert("RGB")
                    patches.append(describe_patch(patch))
                    ink_colors.append(ink)
                    sign_indices.append(index)
    features = np.asarray(patches)
    inks = np.asarray(ink_colors)[:, None]
    return features[:, FACE], features[:, CENTER] == inks, inks, np.asarray(sign_indices)


def match_patch(image: Image.Image) -> tuple[int, float, float]:
    patch = describe_patch(image)
    faces, symbols, inks, owners = reference_bank()
    face_scores = np.sum((faces == patch[FACE]) * FACE_WEIGHTS, axis=1) / FACE_WEIGHTS.sum()
    observed_ink = patch[CENTER] == inks
    ink_weights = np.where(inks == DARK, LEADING_DIGIT, 1)
    ink_scores = 2 * np.sum((symbols & observed_ink) * ink_weights, axis=1) / (
        np.sum(symbols * ink_weights, axis=1) + np.sum(observed_ink * ink_weights, axis=1))
    scores = np.zeros(len(SIGNS))
    np.maximum.at(scores, owners, 0.55 * face_scores + 0.45 * ink_scores)
    # P.101 has a blank center. Reject other signs with a prominent dark marking.
    if np.mean(patch[CENTER] == DARK) > 0.035:
        scores[0] = 0.0
    second, best = np.argsort(scores)[-2:]
    return int(best), float(scores[best]), float(scores[best] - scores[second])


class TemplateDetector:
    def detect(self, image: Image.Image, threshold: float) -> list[Detection]:
        small = image.copy()
        small.thumbnail((1080, 1080), Image.Resampling.BILINEAR)
        scale_x = image.width / small.width
        scale_y = image.height / small.height
        detections = []

        for mask in color_masks(np.asarray(small)):
            # Closing bridges small scratches in the colored outline.
            binary = Image.fromarray(mask.astype(np.uint8) * 255)
            closed = binary.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
            components = component_bounds(np.asarray(closed) > 0)
            candidates = []
            for area, (left, top, right, bottom) in components:
                width, height = right - left, bottom - top
                if (min(width, height) >= 21 and 0.66 <= width / height <= 1.51
                        and 0.18 <= area / (width * height) <= 0.87):
                    candidates.append((area, (left, top, right, bottom)))

            for _, box in sorted(candidates, reverse=True)[:140]:
                index, score, margin = match_patch(small.crop(box))
                sign = SIGNS[index]
                if sign.symbol.isdecimal():
                    # Similar numerals such as 6 and 8 require a strong glyph match.
                    if score < max(threshold, 0.91) or margin < 0.008:
                        continue
                elif score < threshold or margin < 0.024:
                    continue
                left, top, right, bottom = box
                original = (round(left * scale_x), round(top * scale_y),
                            round(right * scale_x), round(bottom * scale_y))
                detections.append(Detection(sign.code, sign.name, score, original))
        return suppress_overlaps(detections, 0.45)


def box_iou(first: Box, second: Box) -> float:
    ax, ay, ar, ab = first
    bx, by, br, bb = second
    intersection = max(0, min(ar, br) - max(ax, bx)) * max(0, min(ab, bb) - max(ay, by))
    union = (ar - ax) * (ab - ay) + (br - bx) * (bb - by) - intersection
    return intersection / union if union else 0.0


def suppress_overlaps(detections: list[Detection], iou_threshold: float) -> list[Detection]:
    result: list[Detection] = []
    for detection in sorted(detections, key=lambda entry: entry.score, reverse=True):
        if all(box_iou(existing.box, detection.box) < iou_threshold for existing in result):
            result.append(detection)
        if len(result) == 100:
            break
    return result
