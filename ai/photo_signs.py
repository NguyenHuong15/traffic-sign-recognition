"""Verify sign symbols and speed numerals inside detections from still images."""

from functools import lru_cache
from math import atan2, degrees, pi
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from app import Box, color_masks, font


PHOTO_SIGN_NAMES = {
    "P.110a": "Cấm xe đạp",
    "P.111a": "Cấm xe gắn máy",
    "P.112": "Cấm người đi bộ",
    "P.115": "Hạn chế trọng tải toàn bộ xe",
    "P.117": "Hạn chế chiều cao",
    "P.124b": "Cấm ô tô quay đầu xe",
    "P.124c": "Cấm rẽ trái và quay đầu xe",
    "P.124d": "Cấm rẽ phải và quay đầu xe",
    "P.124e": "Cấm ô tô rẽ trái và quay đầu xe",
    "P.124f": "Cấm ô tô rẽ phải và quay đầu xe",
    "P.128": "Cấm sử dụng còi",
    "I": "Biển chỉ hướng đến địa danh",
    "R.412a": "Làn đường dành cho xe ô tô khách",
    "R.412b": "Làn đường dành cho xe ô tô con",
    "R.412c": "Làn đường dành cho xe ô tô tải",
    "R.412d": "Làn đường dành cho xe máy",
    "R.412e": "Làn đường dành cho xe buýt",
    "R.412f": "Làn đường dành cho xe ô tô",
    "R.412g": "Làn đường dành cho xe máy và xe đạp",
    "R.412h": "Làn đường dành cho xe đạp",
    "W.240": "Đường hầm",
}
PAIRED_VEHICLE_SIGN_NAME = "Biển ghép cấm xe ba bánh"
REFERENCE_DIR = Path(__file__).with_name("sign_faces")
CATALOG_ART = Path(__file__).resolve().parents[1] / "frontend/src/assets/signs"


def _artwork_pixels(image):
    # Compare the entire illustration, including the border and printed digits.
    with image.resize((64, 64), Image.Resampling.BILINEAR) as small:
        return np.asarray(small, dtype=np.float32) / 255


@lru_cache(maxsize=1)
def artwork_references():
    from app import prepare_image

    examples = []
    for path in sorted(CATALOG_ART.iterdir()):
        if path.suffix in {".webp", ".png", ".jpeg"}:
            with Image.open(path) as original, prepare_image(original) as rgb:
                examples.append((path.stem, _artwork_pixels(rgb)))
    return examples


def match_illustration(image):
    """Handle a standalone catalog illustration or a resized/recompressed copy."""
    if min(image.size) < 32 or not CATALOG_ART.is_dir():
        return None
    query = _artwork_pixels(image)
    distances = sorted((float(np.mean(np.abs(query - reference))), code)
                       for code, reference in artwork_references())
    if len(distances) < 2:
        return None
    best, code = distances[0]
    if best > .035 or distances[1][0] - best < .006:
        return None
    return code, 1 - best


SPEEDS = (40, 50, 60, 80)
READABLE_SPEEDS = tuple(range(10, 100, 10))
FACE_SIZE = 64
DIGIT_SIZE = 80
DIGIT_CENTER = (DIGIT_SIZE - 1) / 2
axis = (np.arange(FACE_SIZE) + .5) / (FACE_SIZE / 2) - 1
radius = axis[:, None] ** 2 + axis[None, :] ** 2
CIRCLE_INK = radius < .78 ** 2
RED_CENTER = radius < .65 ** 2
RED_RING = (radius >= .72 ** 2) & (radius < 1)
DIAGONAL = np.abs(axis[:, None] - axis[None, :])
SIGNED_DIAGONAL = axis[:, None] - axis[None, :]
SLASH_BAND = RED_CENTER & (DIAGONAL < .23)
SLASH_SIDES = RED_CENTER & (DIAGONAL > .35)
WARNING_INK = (np.abs(axis[None, :]) < .47) & (axis[:, None] > -.22) & (axis[:, None] < .79)
digit_axis = (np.arange(DIGIT_SIZE) + .5) / (DIGIT_SIZE / 2) - 1
NUMBER_FACE = digit_axis[:, None] ** 2 + digit_axis[None, :] ** 2 < .75 ** 2
SHIFTS = ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2), (3, 2), (-3, 2), (2, -3), (-2, -3))


def face_ink(rgb: np.ndarray, mask: np.ndarray, contrast: float) -> np.ndarray:
    red, blue = color_masks(rgb)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    usable = mask & ~red
    if not usable.any():
        return np.zeros_like(gray, dtype=np.float32)
    light = max(50, np.percentile(gray[usable], 82))
    ink = ((gray < light * contrast) & usable & ~blue).astype(np.float32)
    return cv2.GaussianBlur(ink, (5, 5), 1.1)


def lane_ink(rgb: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    _, blue = color_masks(rgb)
    ink = ((gray > max(115, np.percentile(gray, 65) + 28)) & ~blue
           & (abs(axis[:, None]) < .85) & (abs(axis[None, :]) < .85))
    return cv2.GaussianBlur(ink.astype(np.float32), (5, 5), 1.1)


@lru_cache(maxsize=3)
def pictogram_references(family: str):
    masks = CIRCLE_INK if family == "P" else WARNING_INK
    pattern = "R.412*" if family == "R" else f"{family}.*"
    paths = {path.stem: path for path in CATALOG_ART.glob(f"{pattern}.webp")}
    paths.update({path.stem: path for path in REFERENCE_DIR.glob(f"{pattern}.png")})
    templates = []
    areas = []
    for path in paths.values():
        with Image.open(path) as image:
            pixels = np.asarray(image.convert("RGB").resize((FACE_SIZE, FACE_SIZE), Image.Resampling.BILINEAR))
        ink = lane_ink(pixels) if family == "R" else face_ink(pixels, masks, .76)
        variants = []
        for angle in (0, -7, 7, -14, 14):
            for scale in (.90, 1., 1.10, 1.22):
                for dx, dy in SHIFTS:
                    transform = cv2.getRotationMatrix2D((31.5, 31.5), angle, scale)
                    transform[:, 2] += (dx, dy)
                    variants.append(cv2.warpAffine(ink, transform, (FACE_SIZE, FACE_SIZE)).ravel())
        vectors = np.asarray(variants)
        areas.append(vectors.sum(axis=1))
        templates.append(vectors / np.maximum(1e-6, np.linalg.norm(vectors, axis=1, keepdims=True)))
    return tuple(paths), np.asarray(templates), np.asarray(areas)


def pictogram(pixels: np.ndarray, family: str, proposal: str) -> tuple[str, float] | None:
    codes, templates, areas = pictogram_references(family)
    mask, contrast = (CIRCLE_INK, .82) if family == "P" else (WARNING_INK, .79)
    ink = (lane_ink(pixels) if family == "R" else face_ink(pixels, mask, contrast)).ravel()
    area = float(ink.sum())
    if area < 30:
        return None
    similarities = np.minimum(1., templates @ (ink / np.linalg.norm(ink)))
    best = similarities.max(axis=1)
    if proposal in {"P.117", "P.117*"} and best[codes.index("P.117")] >= .67:
        return "P.117", float(best[codes.index("P.117")])
    winner, runner_up = np.argsort(best)[-2:][::-1]
    code, score = codes[winner], float(best[winner])
    margin = score - float(best[runner_up])
    if family == "R" and ((score >= .83 and margin >= .045) or (score >= .78 and margin >= .10)):
        return code, score
    if code == "P.111a" and score >= .89 and margin >= .045:
        return code, score
    if code.startswith("P.124") and score >= .84 and margin >= .055:
        return code, score
    if code == "P.107" and score >= .83 and margin >= .09:
        upper = (ink.reshape(FACE_SIZE, FACE_SIZE) > .45) & (SIGNED_DIAGONAL < -.18)
        if np.count_nonzero(upper) >= 55:
            pedicab, _, bus = paired_vehicle_references()
            observed = symbol_vector(upper)
            bus_score = float(observed @ bus)
            if bus_score >= .85 and bus_score - float(observed @ pedicab) >= .10:
                return code, score
    if code in {"P.112", "P.128"} and score >= .83 and margin >= .09:
        return code, score
    if code == "W.240" and score >= .79 and margin >= .03:
        return code, score
    if family == "P":
        # A bicycle's thin frame has less ink than a moped or a loaded bicycle.
        density = np.minimum(area, areas) / np.maximum(area, areas)
        scores = (similarities * density ** .29).max(axis=1)
        first, second = np.argsort(scores)[-2:][::-1]
        if codes[first] == "P.110a" and scores[first] >= .69 and scores[first] - scores[second] >= .035:
            return "P.110a", float(scores[first])
    return None


def number_components(image: Image.Image, *, contrast: float = .74):
    pixels = np.asarray(image.convert("RGB").resize((DIGIT_SIZE, DIGIT_SIZE), Image.Resampling.BILINEAR))
    red, blue = color_masks(pixels)
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    usable = NUMBER_FACE & ~red
    if not usable.any():
        return []
    ink = (gray < contrast * np.percentile(gray[usable], 85)) & usable & ~blue
    _, components, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    glyphs = [(x, y, w, h, components[y:y+h, x:x+w] == index)
              for index, (x, y, w, h, area) in enumerate(stats)
              if index and area >= 12]
    return sorted(glyphs, key=lambda item: item[0])


def digit_vector(mask: np.ndarray) -> np.ndarray:
    pixels = cv2.resize(mask.astype(np.float32), (24, 32), interpolation=cv2.INTER_AREA)
    pixels = cv2.GaussianBlur(pixels, (3, 3), .8).ravel()
    return pixels / np.linalg.norm(pixels)


def digit_components(image: Image.Image, *, contrast: float = .74):
    return [(x, y, width, height, ink) for x, y, width, height, ink in number_components(image, contrast=contrast)
            if height >= 12 and .25 * height <= width <= .95 * height and ink.sum() >= 30]


@lru_cache(maxsize=1)
def digit_references():
    from PIL import ImageDraw

    references = {str(digit): [] for digit in range(10)}
    for speed in SPEEDS:
        with Image.open(CATALOG_ART / f"P.127-{speed}.webp") as sign:
            for digit, glyph in zip(str(speed), digit_components(sign), strict=True):
                references[digit].append(digit_vector(glyph[-1]))
    # The numeral 1 on the official 10 t sign differs from fonts on some systems.
    with Image.open(REFERENCE_DIR / "P.115.png") as sign:
        one = number_components(sign)[0][-1]
        references["1"].append(digit_vector(one))
    for digit, vectors in references.items():
        for size in (42, 54):
            with Image.new("L", (80, 80)) as blank:
                ImageDraw.Draw(blank).text((40, 38), digit, font=font(size), anchor="mm", fill=255)
                mask = np.asarray(blank) > 100
                y, x = np.nonzero(mask)
                vectors.append(digit_vector(mask[min(y):max(y)+1, min(x):max(x)+1]))
    return {digit: np.asarray(vectors) for digit, vectors in references.items()}


@lru_cache(maxsize=1)
def tonne_mark_reference():
    with Image.open(REFERENCE_DIR / "P.115.png") as image:
        return digit_vector(number_components(image)[-1][-1])


def weight_limit_score(marks) -> float | None:
    substantial = [mark for mark in marks if mark[-1].sum() >= 24]
    if not 2 <= len(substantial) <= 4:
        return None
    *digits, (unit_x, unit_y, unit_width, unit_height, unit) = substantial
    if not 8 <= unit_height <= 22 or not .2 * unit_height <= unit_width <= .85 * unit_height:
        return None
    last_x, _, last_width, _, _ = digits[-1]
    if not 0 <= unit_x - last_x - last_width <= 10:
        return None
    for _, y, width, height, _ in digits:
        if not (height >= 18 and .24 * height <= width <= .95 * height
                and unit_height <= .70 * height and abs(unit_y - y) <= .25 * height):
            return None
    unit_vector = digit_vector(unit)
    reference_score = float(unit_vector @ tonne_mark_reference())
    if reference_score < .84:
        return None
    banks = digit_references().values()
    if reference_score - max(float((bank @ unit_vector).max()) for bank in banks) < .05:
        return None
    vectors = [digit_vector(mask) for *_, mask in digits]
    digit_score = min(max(float((bank @ vector).max()) for bank in banks) for vector in vectors)
    if digit_score >= .83:
        return min(1., reference_score, digit_score)
    return None


def has_height_limit_arrows(marks) -> bool:
    upper = []
    lower = []
    for x, y, width, height, ink in marks:
        center_x = x + width / 2
        if not (6 <= height <= 15 and 12 <= width <= 25 and width >= 1.2 * height
                and 31 <= center_x <= 49):
            continue
        rows = ink.sum(axis=1)
        half = height // 2
        top, bottom = rows[:half].mean(), rows[-half:].mean()
        if 9 <= y <= 23 and top >= 1.42 * bottom:
            upper.append(center_x)
        if 49 <= y <= 64 and bottom >= 1.42 * top:
            lower.append(center_x)
    return (any(abs(top - bottom) <= 8 for top in upper for bottom in lower)
            and any(19 <= y <= 41 and height >= 14 for _, y, _, height, _ in marks))


def has_zero_hole(mask: np.ndarray) -> bool:
    background = np.pad(~mask, 1, constant_values=True).astype(np.uint8)
    _, _, stats, _ = cv2.connectedComponentsWithStats(background, connectivity=4)
    holes = [row for row in stats[2:] if row[cv2.CC_STAT_AREA] >= .025 * mask.size]
    return (len(holes) == 1 and holes[0][cv2.CC_STAT_HEIGHT] >= .48 * mask.shape[0]
            and holes[0][cv2.CC_STAT_AREA] >= .11 * mask.size)


def match_speed_digits(glyphs, *, allowed_speeds=SPEEDS) -> tuple[str, float] | None:
    if len(glyphs) != 2:
        return None
    (_, top, _, height, leading), (_, other_top, _, other_height, trailing) = glyphs
    if abs(top - other_top) > 5 or abs(height - other_height) > .20 * height:
        return None
    references = digit_references()
    first = digit_vector(leading)
    ranks = sorted(((float((bank @ first).max()), digit) for digit, bank in references.items()), reverse=True)
    (score, digit), (alternate, _) = ranks[:2]
    speed = 10 * int(digit)
    if speed not in allowed_speeds or score < .90 or score - alternate < .035:
        return None

    last = digit_vector(trailing)
    zero = float((references["0"] @ last).max())
    other = max(float((bank @ last).max()) for label, bank in references.items() if label != "0")
    if zero < .90 or (zero - other < .035 and not has_zero_hole(trailing)):
        return None
    return f"P.127-{speed}", min(score, zero)


def straighten_speed_face(crop: Image.Image) -> Image.Image | None:
    size = (DIGIT_SIZE, DIGIT_SIZE)
    pixels = np.asarray(crop.convert("RGB").resize(size, Image.Resampling.BILINEAR))
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    red, _ = color_masks(pixels)
    pale = (gray > max(68, .77 * np.percentile(gray, 85))) & ~red
    pale &= np.ptp(pixels, axis=2) < .38 * pixels.max(axis=2)
    filled = cv2.morphologyEx(pale.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), dtype=np.uint8))
    contours, _ = cv2.findContours(filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    contour = max(contours, key=cv2.contourArea, default=None)
    if contour is None or len(contour) < 5:
        return None
    center, (width, height), angle = cv2.fitEllipse(contour)
    if min(width, height) < 23 or max(width, height) > 78 or min(width, height) / max(width, height) < .53:
        return None
    if (max(abs(coordinate - DIGIT_CENTER) for coordinate in center) > 10
            or cv2.contourArea(contour) < .76 * pi * width * height / 4):
        return None

    # Undo foreshortening using the white face, then align the digit centers.
    sine, cosine = np.sin(np.deg2rad(angle)), np.cos(np.deg2rad(angle))
    axes = np.array([[cosine, -sine], [sine, cosine]])
    linear = axes @ np.diag((62 / width, 62 / height)) @ axes.T
    affine = np.column_stack((linear, np.full(2, DIGIT_CENTER) - linear @ center))
    gray_border = (115, 115, 115)
    full_face = cv2.warpAffine(pixels, affine, size, borderValue=gray_border)
    with Image.fromarray(full_face) as face:
        glyphs = digit_components(face)
    if len(glyphs) != 2:
        return None
    (x, y, w, h, _), (right, top, rw, rh, _) = glyphs
    roll = degrees(atan2(top + rh / 2 - y - h / 2, right + rw / 2 - x - w / 2))
    if abs(roll) > 38:
        return None
    level = cv2.getRotationMatrix2D((DIGIT_CENTER, DIGIT_CENTER), roll, 1)
    return Image.fromarray(cv2.warpAffine(full_face, level, size, borderValue=gray_border))


def speed_name(code: str) -> str:
    return f"Tốc độ tối đa cho phép {code.split('-')[-1]} km/h"


def read_speed(crop: Image.Image) -> tuple[str, float] | None:
    result = match_speed_digits(digit_components(crop), allowed_speeds=READABLE_SPEEDS)
    if result is not None:
        return result
    corrected = straighten_speed_face(crop)
    if corrected is None:
        return None
    with corrected:
        return match_speed_digits(digit_components(corrected), allowed_speeds=READABLE_SPEEDS)


def has_direction_text(crop: Image.Image, *, allow_text_only: bool = False) -> bool:
    pixels = np.asarray(crop.resize((96, 64), Image.Resampling.BILINEAR))
    _, blue = color_masks(pixels)
    if blue[5:-5, 6:-6].mean() < .68:
        return False
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)[7:-3, 7:-7]
    light = gray > max(90, np.percentile(gray, 60) + 22)
    _, _, stats, _ = cv2.connectedComponentsWithStats(light.astype(np.uint8), connectivity=8)
    text = [(y, height) for _, y, width, height, area in stats[1:]
            if 5 <= height <= 12 and 3 <= width <= 26 and area >= 18]
    for _, y, width, height, area in stats[1:]:
        if height >= 22 and .20 * height <= width <= 1.50 * height and area >= 120:
            if sum(top + height <= y + 2 for top, height in text) >= 3:
                return True
    return allow_text_only and len(text) >= 10 and max(y for y, _ in text) - min(y for y, _ in text) >= 24


def scene_pixels(image: Image.Image):
    ratio = min(1., 960 / max(image.size))
    size = tuple(max(1, round(length * ratio)) for length in image.size)
    with image.resize(size, Image.Resampling.BILINEAR) as small:
        return np.asarray(small, dtype=np.int16), image.width / size[0], image.height / size[1]


def blue_panel_boxes(pixels: np.ndarray, box: Box):
    x, y, right, bottom = box
    height = bottom - y
    white = pixels[y:bottom, x:right].min(axis=2) >= 125
    interior = round(.55 * height)
    dividers = np.flatnonzero(white.mean(axis=0) >= .76)
    dividers = dividers[(dividers >= interior) & (dividers < right - x - interior)]
    if 0 < len(dividers) <= 3 and dividers[-1] - dividers[0] < 3:
        yield x, y, x + dividers[0], bottom
        yield x + dividers[-1] + 1, y, right, bottom
    else:
        yield box


def color_sign_boxes(image: Image.Image):
    """Propose sign faces directly from their outlines, including small signs missed by YOLO."""
    pixels, scale_x, scale_y = scene_pixels(image)
    red, blue = color_masks(pixels)
    kernel = np.ones((3, 3), np.uint8)
    closed = cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:100]:
        x, y, width, height = cv2.boundingRect(contour)
        if min(width, height) >= 15 and .74 <= width / height <= 1.30:
            if cv2.contourArea(contour) >= .65 * width * height:
                yield (round(x * scale_x), round(y * scale_y), round((x + width) * scale_x),
                       round((y + height) * scale_y)), "P"

    r, g, b = pixels.transpose(2, 0, 1)
    blue &= b - r >= 48
    vivid = blue & (r < 95) & (b > 1.5 * g)
    for mask, operation, element in ((vivid, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)),
                                     (blue, cv2.MORPH_CLOSE, kernel)):
        shaped = cv2.morphologyEx(mask.astype(np.uint8), operation, element)
        _, _, components, _ = cv2.connectedComponentsWithStats(shaped, connectivity=8)
        for x, y, width, height, area in components[1:]:
            if min(width, height) < 30 or not .55 <= width / height <= 3.60 or area < .73 * width * height:
                continue
            region = mask[y:y + height, x:x + width]
            rows = np.flatnonzero(region.mean(axis=1) >= .45)
            columns = np.flatnonzero(region.mean(axis=0) >= .45)
            if len(rows) and len(columns):
                box = (x + columns[0], y + rows[0], x + columns[-1] + 1, y + rows[-1] + 1)
                for left, top, right, bottom in blue_panel_boxes(pixels, box):
                    yield (round(left * scale_x), round(top * scale_y), round(right * scale_x),
                           round(bottom * scale_y)), "I"


def no_entry_face(pixels: np.ndarray, red: np.ndarray) -> bool:
    light = pixels.min(axis=2) >= 100
    band = light[24:40, 16:48].mean(axis=1)
    return (red[RED_RING].mean() >= .72 and red[RED_CENTER].mean() >= .53
            and np.count_nonzero(band > .80) >= 4
            and red[16:23, 17:47].mean() >= .77 and red[41:48, 17:47].mean() >= .77)


def symbol_vector(mask: np.ndarray) -> np.ndarray:
    x, y, width, height = cv2.boundingRect(mask.astype(np.uint8))
    patch = cv2.resize(mask[y:y + height, x:x + width].astype(np.float32), (36, 22))
    smoothed = cv2.GaussianBlur(patch, (5, 5), 1)
    return smoothed.ravel() / np.linalg.norm(smoothed)


@lru_cache(maxsize=1)
def paired_vehicle_references():
    references = []
    for code in ("P.111d", "P.111b"):
        with Image.open(REFERENCE_DIR / f"{code}.png") as image:
            references.append(symbol_vector(np.asarray(image.convert("RGB")).max(axis=2) < 120))
    with Image.open(CATALOG_ART / "P.107.webp") as image:
        pixels = np.asarray(image.convert("RGB").resize((FACE_SIZE, FACE_SIZE), Image.Resampling.BILINEAR))
        before_slash = (face_ink(pixels, CIRCLE_INK, .82) > .45) & (SIGNED_DIAGONAL < -.18)
        references.append(symbol_vector(before_slash))
    return references


def has_paired_vehicle_symbols(pixels: np.ndarray) -> bool:
    ink = face_ink(pixels, CIRCLE_INK, .82) > .45
    # A combined vehicle sign has a wide silhouette on each side of the slash.
    symbols = []
    for side in (-1, 1):
        part = ink & (side * SIGNED_DIAGONAL > .18)
        marked = np.argwhere(part)
        if len(marked) < 65:
            return False
        height, width = np.ptp(marked, axis=0) + 1
        if width < 14 or not 6 <= height <= .78 * width:
            return False
        symbols.append(symbol_vector(part))
    pedicab, three_wheeler, bus = paired_vehicle_references()
    top, bottom = symbols
    similarity = float(top @ pedicab)
    return similarity >= .80 and similarity - float(top @ bus) >= .025 and float(bottom @ three_wheeler) >= .84


def has_visible_turn_mark(image: Image.Image, box: Box) -> bool:
    left, top, right, bottom = box
    if min(right - left, bottom - top) < 22:
        return False
    with image.crop(box) as crop:
        pixels = np.asarray(crop.resize((FACE_SIZE, FACE_SIZE), Image.Resampling.BILINEAR))
    return face_ink(pixels, CIRCLE_INK, .63).sum() >= 53


def verify_face(image: Image.Image, box: Box, proposal: str) -> tuple[str, float | None] | None:
    x, y, right, bottom = box
    width, height = right - x, bottom - y
    if min(width, height) < 15:
        return None
    with image.crop(box) as crop:
        pixels = np.asarray(crop.resize((FACE_SIZE, FACE_SIZE), Image.Resampling.BILINEAR))
        red, blue = color_masks(pixels)
        aspect = width / height
        if proposal in {"I", "I.407a", "R.415a"} and min(width, height) >= 28:
            if aspect >= .80 and has_direction_text(crop, allow_text_only=proposal == "I" and aspect >= 1.6):
                return "I", .80 if proposal == "I" else None
            if .55 <= aspect <= .95 and blue[5:-5, 5:-5].mean() >= .65:
                return pictogram(pixels, "R", proposal)
            if proposal == "R.415a" and aspect >= 1.25 and blue[5:-5, 5:-5].mean() >= .68:
                white = (pixels.min(axis=2) >= 130)[6:-6, 8:-8]
                if np.count_nonzero(white.mean(axis=0) >= .62) >= 2:
                    return "R.415a", None
        if .76 <= aspect <= 1.25 and no_entry_face(pixels, red):
            return "P.102", .89
        if min(width, height) < 24:
            return None
        if .72 <= aspect <= 1.37 and red[RED_RING].mean() >= .57 and red[RED_CENTER].mean() <= .43:
            slash = red[SLASH_BAND].mean()
            if slash < .22 and red[RED_CENTER].mean() <= .24:
                marks = number_components(crop)
                if has_height_limit_arrows(marks):
                    return "P.117", .83
                weight = weight_limit_score(marks)
                if weight is not None:
                    return "P.115", weight
            if proposal.startswith("P.127") or proposal == "P" and red[RED_CENTER].mean() < .14:
                speed = read_speed(crop)
                if speed:
                    return speed
            crossed = slash >= .30 and slash - red[SLASH_SIDES].mean() >= .20
            if crossed and min(width, height) >= 38 and has_paired_vehicle_symbols(pixels):
                if proposal == "P.111":
                    return "P.111", None
                if proposal in {"P", "P.123a", "P.123b", "P.124a*"}:
                    return "P.111", .72
            if proposal in {"P.117", "P.117*"} or crossed:
                return pictogram(pixels, "P", proposal)
        if proposal.startswith("W."):
            r, g, b = pixels.transpose(2, 0, 1)
            yellow = (r > 100) & (g > 65) & (r > 1.4 * b) & (g > 1.2 * b) & (g > .52 * r)
            if yellow.mean() >= .14 and red.mean() >= .18:
                return pictogram(pixels, "W", proposal)
    return None
