"""Recognize individual signs on mixed Vietnamese traffic-sign charts."""

from dataclasses import dataclass
from functools import lru_cache
import json
from math import pi
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from app import Box, Detection, color_masks
from .photo_signs import (FACE_SIZE, READABLE_SPEEDS, digit_components, match_speed_digits,
                          no_entry_face, speed_name)
from .sign_charts import (FACE, RIM, SIGN_NAMES, SIZE, classify_chart_face, printed_label,
                          rank_faces, read_captions)


REFERENCE_DIR = Path(__file__).with_name("sign_faces") / "general"
GRID = (np.arange(SIZE, dtype=np.float32) + .5) / SIZE
INSIDE_TRIANGLE = ((GRID[:, None] > .24) & (GRID[:, None] < .87)
                   & (abs(GRID[None, :] - .5) < .49 * (GRID[:, None] - .11)))


@dataclass
class ChartResult:
    detections: list[Detection]
    unclassified: list[Box]


def colored_regions(pixels: np.ndarray):
    red, blue = color_masks(pixels)
    r, g, b = pixels.astype(np.int16).transpose(2, 0, 1)
    yellow = (r > 112) & (g > 88) & (r - b > 37) & (g - b > 23) & (g > .63 * r)
    green = (g > 75) & (g - r > 23) & (g - b > 21)
    return red, blue, yellow, green


def sign_family(pixels: np.ndarray, extent: float, aspect: float, circularity: float) -> str | None:
    red, blue, yellow, green = colored_regions(pixels)
    circle = .79 <= aspect <= 1.22 and .64 <= extent <= .86 and circularity >= .72
    if circle and ((red | blue)[RIM].mean() >= .60):
        blue_circle = blue[RIM].mean() >= .59 and red[RIM].mean() < .22 and blue[FACE].mean() >= .52
        return "mandatory" if blue_circle else "prohibition"
    if .84 <= aspect <= 1.18 and .66 <= extent <= .92 and circularity >= .75 and red[FACE].mean() > .43:
        return "prohibition"
    if yellow.mean() >= .20 and red.mean() >= .038 and .82 <= aspect <= 1.55 and .33 <= extent <= .70:
        return "warning"
    if .31 <= aspect <= 6.2 and extent >= .67 and ((blue | green).mean() >= .43):
        return "board"
    return None


def candidate_regions(image: Image.Image):
    scale = min(1., 1700 / max(image.size))
    size = tuple(max(1, round(edge * scale)) for edge in image.size)
    with image.resize(size, Image.Resampling.BILINEAR) as view:
        pixels = np.asarray(view)
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    if (pixels.min(axis=2) >= 219).mean() < .55:
        return []

    red, blue, yellow, green = colored_regions(pixels)
    mask = red | blue | yellow | green
    neutral = (gray < 178) & (np.ptp(pixels, axis=2) < 43)
    width, height = size
    regions = []
    connected = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    for shape, color in ((connected, True), (neutral, False)):
        contours, _ = cv2.findContours(shape.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w < 11 or h < 11 or w * h > width * height * .11:
                continue
            extent = cv2.contourArea(contour) / (w * h)
            crop = cv2.resize(pixels[y:y + h, x:x + w], (SIZE, SIZE), interpolation=cv2.INTER_LINEAR)
            if color:
                perimeter = cv2.arcLength(contour, True)
                circularity = 4 * pi * cv2.contourArea(contour) / max(1., perimeter ** 2)
                family = sign_family(crop, extent, w / h, circularity)
            else:
                # White supplementary signs have a closed rectangular frame.
                bright = (crop.min(axis=2) > 172).mean()
                family = "supplementary" if .42 <= w / h <= 5.8 and extent >= .72 and bright >= .36 else None
            if family:
                regions.append(((x, y, x + w, y + h), family))

    # Layout is used to distinguish an illustration from an ordinary photograph.
    # No code depends on where the sign is placed within a chart.
    counts = {family: sum(1 for _, current in regions if current == family)
              for family in ("prohibition", "mandatory", "warning", "board", "supplementary")}
    if (not 7 <= len(regions) <= 330 or sum(count >= 3 for count in counts.values()) < 2
            or max(counts["mandatory"], counts["warning"], counts["board"]) < 3):
        return []
    if len({round((top + bottom) / (2 * height) * 18) for (_, top, _, bottom), _ in regions}) < 2:
        return []

    # Remove alternate contours belonging to the same sign, such as the
    # black symbol inside a blue rectangle.
    regions.sort(key=lambda item: (item[0][2] - item[0][0]) * (item[0][3] - item[0][1]), reverse=True)
    unique = []
    for box, family in regions:
        if not any(same_region(box, existing) for existing, _ in unique):
            unique.append((box, family))
    heights = [bottom - top for (_, top, _, bottom), family in unique
               if family in {"warning", "mandatory", "board"}]
    typical_height = float(np.median(heights)) if heights else 0.
    sx, sy = image.width / width, image.height / height
    return [((round(left * sx), round(top * sy), round(right * sx), round(bottom * sy)), family)
            for (left, top, right, bottom), family in sorted(unique, key=lambda item: item[0][1])
            if family != "prohibition" or bottom - top >= .60 * typical_height]


def same_region(first: Box, second: Box) -> bool:
    left, top, right, bottom = first
    x, y, edge, base = second
    overlap = max(0, min(right, edge) - max(left, x)) * max(0, min(bottom, base) - max(top, y))
    return overlap >= .72 * min((right - left) * (bottom - top), (edge - x) * (base - y))


def reference_family(code: str) -> str:
    if code.startswith("W."):
        if code.startswith(("W.242", "W.243")):
            return "supplementary"
        return "warning"
    if code.startswith("R.30"):
        return "mandatory"
    if code.startswith("S.") and not code.startswith(("S.509a", "S.509b")):
        return "supplementary"
    return "board"


def features(pixels: np.ndarray, family: str) -> np.ndarray:
    red, blue, yellow, green = colored_regions(pixels)
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY).astype(np.float32)
    background = float(np.median(gray))
    light = np.clip((gray - background - 9.) / 72., 0, 1)
    dark = np.clip((background - gray - 12.) / 62., 0, 1)
    if family == "prohibition":
        masks = (dark * FACE * ~(red | blue), .65 * red * FACE,
                 .75 * blue * FACE, .55 * light * FACE)
    elif family == "warning":
        inverted = yellow[12:23, 11:37].sum() > 1.45 * yellow[30:41, 11:37].sum()
        interior = INSIDE_TRIANGLE[::-1] if inverted else INSIDE_TRIANGLE
        yellow_light = float(np.percentile(gray[interior], 82))
        ink = np.clip((yellow_light - gray - 18.) / max(55., yellow_light * .46), 0, 1)
        masks = (ink * interior * ~red, .13 * yellow)
    elif family == "mandatory":
        masks = (light * FACE * ~red, 1.1 * (red & FACE))
    elif family == "board":
        # Restrict normalization to the face, keeping white pictograms and
        # black pictograms on inset panels in distinct channels.
        inset = (abs(GRID[:, None] - .5) < .46) & (abs(GRID[None, :] - .5) < .46)
        masks = (light * inset * ~yellow, 1.35 * dark * inset * ~(red | blue | green),
                 1.1 * red, .65 * yellow)
    else:
        masks = (dark * ~(red | blue), red)
    return np.stack([cv2.GaussianBlur(mask.astype(np.float32), (5, 5), 1.05) for mask in masks])


def glyph_features(ink: np.ndarray, family: str):
    # A symbol can be drawn at a different size in an older illustration.
    # Preserve its proportions while comparing the centered strokes.
    visible = ink[0] if family == "warning" else ink[:2].max(axis=0)
    rows, columns = np.where(visible > max(.15, .38 * float(visible.max())))
    if len(rows) < 12:
        return np.zeros_like(ink)
    stamp = ink[:, rows.min():rows.max() + 1, columns.min():columns.max() + 1]
    height, width = stamp.shape[1:]
    ratio = 34 / max(height, width)
    height, width = max(1, round(height * ratio)), max(1, round(width * ratio))
    left, top = (SIZE - width) // 2, (SIZE - height) // 2
    result = np.zeros_like(ink)
    result[:, top:top + height, left:left + width] = np.stack([
        cv2.resize(channel, (width, height), interpolation=cv2.INTER_LINEAR) for channel in stamp
    ])
    return result


@lru_cache(maxsize=1)
def chart_catalog():
    return json.loads((REFERENCE_DIR / "catalog.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def reference_names():
    return {**SIGN_NAMES, **{code: name for code, name, _ in chart_catalog()["signs"]}}


@lru_cache(maxsize=2)
def references(legacy: bool = False):
    catalog = chart_catalog()
    cell, columns = catalog["cell_size"], catalog["columns"]
    if legacy:
        atlas_name = "legacy-atlas.webp"
        rows = [(code, reference_names().get(code) or speed_name(code), aspect, family)
                for code, family, aspect in json.loads((REFERENCE_DIR / "legacy.json").read_text(encoding="utf-8"))]
    else:
        atlas_name = "atlas.webp"
        rows = [(code, name, aspect, reference_family(code)) for code, name, aspect in catalog["signs"]]
    data = {}
    with Image.open(REFERENCE_DIR / atlas_name) as atlas:
        for index, (code, name, aspect, family) in enumerate(rows):
            x, y = index % columns * cell, index // columns * cell
            with atlas.crop((x, y, x + cell, y + cell)) as tile:
                pixels = np.asarray(tile.resize((SIZE, SIZE), Image.Resampling.BILINEAR))
            ink = features(pixels, family)
            variants = []
            for zoom in (.91, 1., 1.1):
                for dx, dy in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2)):
                    transform = cv2.getRotationMatrix2D(((SIZE - 1) / 2, (SIZE - 1) / 2), 0, zoom)
                    transform[:, 2] += (dx, dy)
                    shifted = [cv2.warpAffine(channel, transform, (SIZE, SIZE)) for channel in ink]
                    variants.append(np.asarray(shifted).ravel())
            glyph = glyph_features(ink, family).ravel()
            data.setdefault(family, []).append((code, name, aspect, variants, glyph))
    return {family: compile_bank(rows) for family, rows in data.items()}


def compile_bank(rows):
    codes, names, aspects, vectors, glyphs = zip(*rows)
    shapes = np.asarray(vectors, dtype=np.float32)
    symbols = np.asarray(glyphs, dtype=np.float32)
    return (codes, names, np.asarray(aspects), shapes, np.einsum("ijk,ijk->ij", shapes, shapes),
            symbols, np.einsum("ik,ik->i", symbols, symbols))


def choices(crop: Image.Image, family: str, *, legacy: bool = False):
    bank = references(legacy).get(family)
    if bank is None:
        return []
    codes, names, aspects, shapes, masses, symbols, symbol_masses = bank
    pixels = np.asarray(crop.resize((SIZE, SIZE), Image.Resampling.BILINEAR))
    feature = features(pixels, family)
    ink = feature.ravel()
    matches = 2 * np.einsum("ijk,k->ij", shapes, ink)
    fit = (matches / np.maximum(8., masses + ink @ ink)).max(axis=1)
    if family in {"warning", "mandatory", "board"}:
        center = glyph_features(feature, family).ravel()
        similarity = 2 * np.einsum("ik,k->i", symbols, center) / np.maximum(8., symbol_masses + center @ center)
        fit = .64 * fit + .36 * similarity
    aspect = crop.width / crop.height
    fit *= np.exp(-.44 * np.abs(np.log(aspects / aspect)))
    rows = {}
    for score, code, name in zip(fit, codes, names, strict=True):
        if code not in rows or score > rows[code][0]:
            rows[code] = float(score), code, name
    return sorted(rows.values(), reverse=True)


def verify_rank(ranked, family: str, captions: dict[str, float]):
    score, code, name = ranked[0]
    margin = score - ranked[1][0]
    minimum, gap = {
        "warning": (.78, .045),
        "mandatory": (.86, .037),
        "board": (.76, .070),
        "supplementary": (.83, .085),
    }[family]
    if score >= minimum and margin >= gap:
        return score, code, name
    for fit, candidate, title in ranked[:5]:
        printed = captions.get(candidate, 0.)
        if printed >= .86 and fit >= max(.60, score - .15):
            return .55 * printed + .45 * fit, candidate, title
    return None


def verify_prohibition(crop: Image.Image, captions: dict[str, float]):
    pixels = np.asarray(crop.resize((FACE_SIZE, FACE_SIZE), Image.Resampling.BILINEAR))
    red, _ = color_masks(pixels)
    if no_entry_face(pixels, red):
        return .94, "P.102", SIGN_NAMES["P.102"]
    pixels = np.asarray(crop.resize((SIZE, SIZE), Image.Resampling.BILINEAR))
    red, blue = color_masks(pixels)
    if red[RIM].mean() >= .68 and red[FACE].mean() < .23 and blue[FACE].mean() < .12:
        gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
        if (gray[FACE & ~red] >= 180).mean() >= .97:
            return .91, "P.101", SIGN_NAMES["P.101"]
        speed = match_speed_digits(digit_components(crop, contrast=.84), allowed_speeds=READABLE_SPEEDS)
        if speed is not None:
            return speed[1], speed[0], speed_name(speed[0])
    if red[FACE].mean() >= .47:
        ranks = rank_faces(pixels)
        if ranks[0][1] == "R.122" and ranks[0][0] >= .82:
            return ranks[0][0], "R.122", SIGN_NAMES["R.122"]
    result = classify_chart_face(crop, captions)
    if result is None:
        return None
    code, score = result
    return score, code, SIGN_NAMES.get(code) or speed_name(code)


def identify_face(crop: Image.Image, family: str, hints):
    if family == "warning":
        pixels = np.asarray(crop.resize((SIZE, SIZE), Image.Resampling.BILINEAR))
        red, _, yellow, _ = colored_regions(pixels)
        face = red | yellow
        if face[:SIZE // 4].mean() > 1.55 * face[3 * SIZE // 4:].mean():
            if yellow[INSIDE_TRIANGLE[::-1]].mean() >= .88:
                return .95, "W.208", reference_names()["W.208"]
    legacy = choices(crop, family, legacy=True)
    if legacy:
        score, code, name = legacy[0]
        margin = score - legacy[1][0] if len(legacy) > 1 else score
        if (score >= .94 and margin >= .045) or (score >= .985 and margin >= .019):
            return score, code, name

    verified = (verify_prohibition(crop, hints) if family == "prohibition"
                else verify_rank(choices(crop, family), family, hints))
    if verified is not None and legacy and legacy[0][0] >= .93:
        plausible = {code for fit, code, _ in legacy if fit >= legacy[0][0] - .065}
        if verified[1] not in plausible:
            return None
    return verified


def detect_mixed_chart(image: Image.Image, threshold: float) -> ChartResult | None:
    regions = candidate_regions(image)
    if not regions:
        return None
    pixels = np.asarray(image)
    valid_codes = {*SIGN_NAMES, *(row[0] for row in chart_catalog()["signs"])}
    labels = [printed_label(pixels, box) for box, _ in regions]
    captions = read_captions([line if line is not None and line.shape[0] >= 4 else None for line in labels],
                             valid_codes=valid_codes, views=1)
    detections = []
    unclassified = []
    for (box, family), hints in zip(regions, captions, strict=True):
        with image.crop(box) as crop:
            verified = identify_face(crop, family, hints)
        if verified is not None and verified[0] >= threshold:
            score, code, name = verified
            detections.append(Detection(code, name, score, box))
        else:
            unclassified.append(box)
    return ChartResult(sorted(detections, key=lambda item: item.score, reverse=True), unclassified)
