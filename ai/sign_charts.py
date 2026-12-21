"""Locate and verify sign faces on a flat prohibition-sign chart."""

from functools import lru_cache
from itertools import groupby
from math import ceil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from app import Box, Detection, color_masks
from .photo_signs import READABLE_SPEEDS, digit_components, match_speed_digits, number_components, speed_name


REFERENCES = Path(__file__).with_name("sign_faces") / "prohibition"
SIGN_NAMES = {
    "P.101": "Đường cấm",
    "P.102": "Cấm đi ngược chiều",
    "P.103a": "Cấm xe ô tô",
    "P.103b": "Cấm xe ô tô rẽ phải",
    "P.103c": "Cấm xe ô tô rẽ trái",
    "P.104": "Cấm xe máy",
    "P.105": "Cấm xe ô tô và xe máy",
    "P.106a": "Cấm xe ô tô tải",
    "P.106b": "Cấm xe ô tô tải vượt khối lượng ghi trên biển",
    "P.106c": "Cấm xe chở hàng nguy hiểm",
    "P.107": "Cấm xe ô tô khách và xe ô tô tải",
    "P.107a": "Cấm xe ô tô khách",
    "P.107b": "Cấm xe ô tô taxi",
    "P.108": "Cấm xe kéo rơ-moóc",
    "P.108a": "Cấm xe sơ-mi rơ-moóc",
    "P.109": "Cấm máy kéo",
    "P.110a": "Cấm xe đạp",
    "P.110b": "Cấm xe đạp thồ",
    "P.111a": "Cấm xe gắn máy",
    "P.111b": "Cấm xe ba bánh có động cơ (xe lam)",
    "P.111c": "Cấm xe ba bánh có động cơ (xe lôi máy)",
    "P.111d": "Cấm xe ba bánh không có động cơ",
    "P.112": "Cấm người đi bộ",
    "P.113": "Cấm xe người kéo, đẩy",
    "P.114": "Cấm xe vật nuôi kéo",
    "P.115": "Hạn chế trọng tải toàn bộ xe",
    "P.116": "Hạn chế tải trọng trên trục xe",
    "P.117": "Hạn chế chiều cao",
    "P.118": "Hạn chế chiều ngang xe",
    "P.119": "Hạn chế chiều dài xe",
    "P.120": "Hạn chế chiều dài xe kéo rơ-moóc hoặc sơ-mi rơ-moóc",
    "P.121": "Cự ly tối thiểu giữa hai xe",
    "R.122": "Dừng lại",
    "P.123a": "Cấm rẽ trái",
    "P.123b": "Cấm rẽ phải",
    "P.124a": "Cấm quay đầu xe",
    "P.124b": "Cấm ô tô quay đầu xe",
    "P.124c": "Cấm rẽ trái và quay đầu xe",
    "P.124d": "Cấm rẽ phải và quay đầu xe",
    "P.124e": "Cấm ô tô rẽ trái và quay đầu xe",
    "P.124f": "Cấm ô tô rẽ phải và quay đầu xe",
    "P.125": "Cấm vượt",
    "P.126": "Cấm xe ô tô tải vượt",
    "P.128": "Cấm sử dụng còi",
    "P.129": "Kiểm tra",
    "P.130": "Cấm dừng xe và đỗ xe",
    "P.131a": "Cấm đỗ xe",
    "P.131b": "Cấm đỗ xe vào ngày lẻ",
    "P.131c": "Cấm đỗ xe vào ngày chẵn",
    "P.132": "Nhường đường cho xe đi ngược chiều qua đường hẹp",
    "DP.133": "Hết cấm vượt",
    "DP.134": "Hết tốc độ tối đa cho phép",
    "DP.135": "Hết tất cả các lệnh cấm",
    "P.136": "Cấm đi thẳng",
    "P.137": "Cấm rẽ trái, rẽ phải",
    "P.138": "Cấm đi thẳng, rẽ trái",
    "P.139": "Cấm đi thẳng, rẽ phải",
    "P.140": "Cấm xe công nông và các loại xe tương tự",
}

SIZE = 48
axis = (np.arange(SIZE) + .5) * (2 / SIZE) - 1
radius = axis[:, None] ** 2 + axis[None, :] ** 2
RIM = (radius > .76 ** 2) & (radius < .96 ** 2)
FACE = radius < .72 ** 2


def chart_faces(image: Image.Image) -> list[Box]:
    """Find circles of similar size on at least two rows of a light printed chart."""
    ratio = min(1., 1600 / max(image.size))
    size = tuple(max(1, round(edge * ratio)) for edge in image.size)
    with image.resize(size, Image.Resampling.BILINEAR) as view:
        pixels = np.asarray(view)
    if (pixels.min(axis=2) >= 220).mean() < .61:
        return []
    red, blue = color_masks(pixels)
    mask = (red | blue).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    candidates = []
    for contour in contours:
        x, y, width, height = cv2.boundingRect(contour)
        if min(width, height) < 22 or not .84 <= width / height <= 1.18:
            continue
        if not .67 <= cv2.contourArea(contour) / (width * height) <= .87:
            continue
        rim = cv2.resize(mask[y:y + height, x:x + width], (SIZE, SIZE), interpolation=cv2.INTER_NEAREST)
        if rim[RIM].mean() >= .72:
            candidates.append((x, y, width, height))
    if not 6 <= len(candidates) <= 180:
        return []

    # Printed faces on a row have a common height and vertical center. Keep the
    # slightly smaller STOP octagon when it sits on one of those same rows.
    typical = np.median([item[3] for item in candidates])
    rows = []
    for item in sorted(candidates, key=lambda box: box[1] + box[3] / 2):
        x, y, width, height = item
        if .70 * typical <= height <= 1.22 * typical:
            center = y + height / 2
            if rows and abs(center - rows[-1][0]) <= .24 * typical:
                rows[-1][1].append(item)
            else:
                rows.append((center, [item]))
    rows = [items for _, items in rows if len(items) >= 3]
    if len(rows) < 2:
        return []
    sx, sy = image.width / size[0], image.height / size[1]
    return [(round(x * sx), round(y * sy), round((x + w) * sx), round((y + h) * sy))
            for items in rows for x, y, w, h in sorted(items)]


def ink_channels(face: np.ndarray) -> tuple[np.ndarray, str]:
    red, blue = color_masks(face)
    gray = cv2.cvtColor(face, cv2.COLOR_RGB2GRAY)
    dark = (gray < 170) & ~red & ~blue
    group = "end" if blue[RIM].mean() >= .48 else "parking" if blue[FACE].mean() >= .42 else "red"
    light = gray > 157
    masks = (dark, red, blue) if group != "parking" else (light, red, blue)
    if group == "end":
        # Outlined numerals and vehicle symbols can be much lighter than the slash.
        masks = ((gray < 233) & ~red & ~blue, red & FACE, blue & FACE)
    ink = np.stack([cv2.GaussianBlur((mask & FACE).astype(np.float32), (5, 5), 1.)
                    for mask in masks])
    weights = (.85, .50, .9) if group == "parking" else (1.65, .66, .7)
    return ink * np.asarray(weights, dtype=np.float32)[:, None, None], group


@lru_cache(maxsize=1)
def template_bank():
    banks = {}
    for path in sorted(REFERENCES.glob("*.webp")):
        code = path.stem.split("-")[0]
        with Image.open(path) as reference:
            pixels = np.asarray(reference.resize((SIZE, SIZE), Image.Resampling.BILINEAR))
        ink, group = ink_channels(pixels)
        variants = []
        for zoom in (.88, 1., 1.13):
            for dx, dy in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3), (2, 2), (-2, -2)):
                transform = cv2.getRotationMatrix2D(((SIZE - 1) / 2, (SIZE - 1) / 2), 0, zoom)
                transform[:, 2] += (dx, dy)
                vectors = [cv2.warpAffine(channel, transform, (SIZE, SIZE)) * FACE for channel in ink]
                variants.append(np.asarray(vectors).ravel())
        codes, shapes = banks.setdefault(group, ([], []))
        codes.append(code)
        shapes.append(variants)
    return {group: make_bank(codes, arrays) for group, (codes, arrays) in banks.items()}


def make_bank(codes, arrays):
    shapes = np.asarray(arrays, dtype=np.float32)
    return codes, shapes, np.einsum("ijk,ijk->ij", shapes, shapes)


def rank_faces(pixels: np.ndarray) -> list[tuple[float, str]]:
    ink, group = ink_channels(pixels)
    codes, shapes, mass = template_bank()[group]
    vector = ink.ravel()
    matches = 2 * np.einsum("ijk,k->ij", shapes, vector)
    scores = (matches / np.maximum(12., mass + vector @ vector)).max(axis=1)
    if vector.sum() < 3:
        return [(1., "P.101")]
    best = {}
    for code, score in zip(codes, scores, strict=True):
        best[code] = max(best.get(code, 0.), float(score))
    return sorted(((score, code) for code, score in best.items()), reverse=True)


def printed_label(pixels: np.ndarray, box: Box) -> np.ndarray | None:
    x, y, right, bottom = box
    height, width = bottom - y, right - x
    region = pixels[bottom:bottom + max(9, round(.34 * height)),
                    x + round(.14 * width):right - round(.14 * width)]
    if not region.size:
        return None
    gray = cv2.cvtColor(region, cv2.COLOR_RGB2GRAY)
    ink = gray < 183
    red, blue = color_masks(region)
    ink &= ~red & ~blue
    row_ink = ink.sum(axis=1)
    rows = np.flatnonzero(row_ink >= max(3, round(.082 * height)))
    runs = np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1)
    for run in runs:
        if len(run) < 3 or run[0] > .24 * height:
            continue
        if len(run) > max(6, round(.17 * height)):
            # A subtitle may touch the code in a small raster. Split at the
            # gap in ink coverage between the first and second lines.
            span = row_ink[run]
            valley = next((i for i in range(3, min(len(span), max(7, round(.18 * height))))
                           if span[i] <= .44 * span[:i].max()), None)
            if valley is None:
                continue
            run = run[:valley]
        top = run[0] - 1 if run[0] and row_ink[run[0] - 1] >= 3 else run[0]
        bottom = run[-1] + 1
        left = np.flatnonzero(ink[top:bottom].any(axis=0))
        if len(left) < 5 or left[-1] - left[0] > .59 * width:
            continue
        line = 1. - gray[top:bottom, left[0]:left[-1] + 1].astype(np.float32) / 255.
        return line
    return None


@lru_cache(maxsize=1)
def caption_model():
    import onnxruntime as ort

    model_dir = REFERENCES / "ocr"
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    model = ort.InferenceSession(str(model_dir / "en_PP-OCRv3_rec_infer.onnx"),
                                 sess_options=options, providers=["CPUExecutionProvider"])
    alphabet = ["", *(model_dir / "en_dict.txt").read_text(encoding="utf-8").splitlines(), " "]
    return model, model.get_inputs()[0].name, alphabet


def caption_input(ink: np.ndarray, padding: int, interpolation: int) -> np.ndarray:
    ink = np.pad(ink, padding)
    width = min(320, ceil(48 * ink.shape[1] / ink.shape[0]))
    surface = np.zeros((3, 48, 320), dtype=np.float32)
    surface[:, :, :width] = cv2.resize(1. - 2. * ink, (width, 48), interpolation=interpolation)
    return surface


def read_captions(crops: list[np.ndarray | None], *, valid_codes=SIGN_NAMES, views: int = 3) -> list[dict[str, float]]:
    labels = [{} for _ in crops]
    indices = [index for index, crop in enumerate(crops) if crop is not None]
    if not indices:
        return labels
    model, input_name, alphabet = caption_model()
    for start in range(0, len(indices), 12):
        batch = indices[start:start + 12]
        transforms = ((0, cv2.INTER_LINEAR), (1, cv2.INTER_CUBIC), (2, cv2.INTER_LINEAR))[:views]
        inputs = np.stack([caption_input(crops[index], pad, method)
                           for index in batch for pad, method in transforms])
        rows = model.run(None, {input_name: inputs})[0]
        for index, probabilities in zip(np.repeat(batch, len(transforms)), rows, strict=True):
            winners = probabilities.argmax(axis=1)
            tokens = [(alphabet[key], max(probabilities[step, key] for step, _ in steps))
                      for key, steps in groupby(enumerate(winners), key=lambda item: item[1]) if key]
            if not tokens:
                continue
            text = "".join(character for character, _ in tokens).strip().lower()
            confidence = float(np.mean([value for _, value in tokens]))
            explicit = text.upper()
            if explicit in valid_codes:
                labels[index][explicit] = max(labels[index].get(explicit, 0.), confidence)
            number = text[:3].translate(str.maketrans({"i": "1", "l": "1"}))
            suffix = text[3:]
            if suffix == "h":  # The closed loop of a small printed b can disappear.
                suffix = "b"
                confidence *= .92
            for prefix in ("P", "R", "DP", "W", "I", "S"):
                key = f"{prefix}.{number}{suffix}"
                if key in valid_codes:
                    labels[index][key] = max(labels[index].get(key, 0.), confidence)
    return labels


def classify_chart_face(crop: Image.Image, labels: dict[str, float]) -> tuple[str, float] | None:
    pixels = np.asarray(crop.resize((SIZE, SIZE), Image.Resampling.BILINEAR))
    red, blue = color_masks(pixels)
    if red[RIM].mean() >= .62 and red[FACE].mean() <= .18 and blue[FACE].mean() < .10:
        speed = match_speed_digits(digit_components(crop), allowed_speeds=READABLE_SPEEDS)
        if speed is not None:
            return speed
        if any(width >= 2.8 * height and y >= 39 and ink.sum() >= 100
               for _, y, width, height, ink in number_components(crop)):
            return "P.116", .88
    by_shape = rank_faces(pixels)
    (score, code), *alternates = by_shape
    if score >= .89 and (not alternates or score - alternates[0][0] >= .065):
        return code, score

    # The code printed below the sign disambiguates variants of the artwork.
    # Require the sign face to support the text and ignore other captions.
    contenders = [(confidence, key, match) for match, key in by_shape
                  if match >= .50 and (confidence := labels.get(key, 0.)) >= .77]
    if contenders:
        confidence, key, fit = max(contenders)
        if confidence >= .89 or score - fit <= .18:
            return key, min(.96, .45 * fit + .55 * confidence)
    if score >= .76 and (not alternates or score - alternates[0][0] >= .09):
        return code, score
    return None


def detect_chart(image: Image.Image) -> list[Detection] | None:
    boxes = chart_faces(image)
    if not boxes:
        return None
    pixels = np.asarray(image)
    captions = read_captions([printed_label(pixels, box) for box in boxes])
    detected = []
    for box, caption in zip(boxes, captions, strict=True):
        with image.crop(box) as face:
            result = classify_chart_face(face, caption)
        if result is not None:
            code, score = result
            detected.append(Detection(code, SIGN_NAMES.get(code) or speed_name(code), score, box))
    return detected if len(detected) >= .6 * len(boxes) else None
