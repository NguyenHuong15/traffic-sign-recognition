"""Traffic AI command line, desktop interface and shared inference utilities."""

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from functools import lru_cache, partial
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from typing import Literal, Sequence
from urllib.request import urlopen

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, UnidentifiedImageError


# Image preparation and sign artwork

def prepare_image(image: Image.Image) -> Image.Image:
    ImageOps.exif_transpose(image, in_place=True)
    if image.has_transparency_data:
        background = Image.new("RGBA", image.size, "#808080")
        background.alpha_composite(image.convert("RGBA"))
        return background.convert("RGB")
    return image.convert("RGB")


@dataclass(frozen=True)
class Sign:
    code: str
    name: str
    symbol: str


SIGNS = (
    Sign("P.101", "Đường cấm", "ring"),
    Sign("P.102", "Cấm đi ngược chiều", "bar"),
    *(Sign("P.127", f"Tốc độ tối đa {speed} km/h", str(speed))
      for speed in (30, 40, 50, 60, 70, 80)),
    Sign("P.130", "Cấm dừng xe và đỗ xe", "cross"),
    Sign("R.301a", "Chỉ được đi thẳng", "up"),
    Sign("R.301b", "Chỉ được rẽ phải", "right"),
    Sign("R.301c", "Chỉ được rẽ trái", "left"),
)

RED = "#c42b31"
BLUE = "#205cab"
WHITE = "#f6f5eb"
ARROWS = {"up": 0, "right": 270, "left": 90, "keep": 0}


@lru_cache(maxsize=48)
def font(size: int, narrow: bool = False):
    windows_fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    candidates = ["arialbd.ttf", "DejaVuSans-Bold.ttf"]
    if narrow:
        candidates.insert(0, "ARIALNB.TTF")
    for candidate in candidates:
        for path in (windows_fonts / candidate, Path(candidate)):
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def sign_image(symbol: str, scale=1.0, turn=0, narrow=False) -> Image.Image:
    """Draw an original 160×160 RGBA reference sign."""
    size = 160
    image = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(image)
    draw.ellipse((0, 0, 159, 159), fill=BLUE if symbol in ARROWS else RED)
    ink = Image.new("RGBA", image.size)
    pen = ImageDraw.Draw(ink)

    if symbol == "bar":
        pen.rectangle((26, 66, 134, 94), fill=WHITE)
    elif symbol == "keep":
        pen.polygon(((80, 20), (97, 40), (89, 40), (89, 140),
                     (71, 140), (71, 40), (63, 40)), fill=WHITE)
    elif symbol in ARROWS:
        pen.polygon(((80, 26), (112, 66), (92, 66), (92, 133),
                     (68, 133), (68, 66), (48, 66)), fill=WHITE)
        ink = ink.rotate(ARROWS[symbol])
    else:
        draw.ellipse((18, 18, 141, 141), fill=BLUE if symbol == "cross" else WHITE)
        if symbol == "cross":
            pen.line((33, 33, 127, 127), fill=RED, width=17)
            pen.line((127, 33, 33, 127), fill=RED, width=17)
        elif symbol.isdecimal():
            typeface = font(76, narrow)
            if not narrow:
                typeface = font(67)
            left, top, right, bottom = pen.textbbox((0, 0), symbol, font=typeface)
            pen.text(((size - right - left) / 2, (size - bottom - top) / 2),
                     symbol, font=typeface, fill="#1c2227")

    if scale != 1.0:
        side = round(scale * size)
        resized = ink.resize((side, side), Image.Resampling.BICUBIC)
        ink = Image.new("RGBA", image.size)
        offset = (size - side) // 2
        ink.paste(resized, (offset, offset))
    image.alpha_composite(ink)
    return image.rotate(turn, Image.Resampling.BICUBIC)


def sample_image() -> Image.Image:
    """Create a four-sign illustration for a self-contained demo."""
    width, height = 1120, 660
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    horizon = 360
    for y in range(horizon + 1):
        shade = y / horizon
        sky = (round(129 + 77 * shade), round(188 + 33 * shade), round(207 + 15 * shade))
        draw.line((0, y, width, y), fill=sky)
    draw.ellipse((810, 55, 934, 179), fill="#f4e3b0")
    draw.polygon(((0, 337), (153, 232), (302, 311), (493, 195), (661, 317),
                  (894, 217), (1120, 329), (1120, 441), (0, 441)), fill="#8aaeb0")
    draw.polygon(((0, 338), (171, 286), (311, 375), (474, 299), (597, 357),
                  (801, 296), (1120, 343), (1120, 660), (0, 660)), fill="#5b8775")
    draw.polygon(((0, 447), (328, 396), (583, 393), (1120, 419),
                  (1120, 660), (0, 660)), fill="#abb485")
    draw.polygon(((500, 373), (573, 373), (1120, 660), (0, 660)), fill="#495660")
    draw.line(((500, 383), (19, 660)), fill="#dde0c9", width=5)
    draw.line(((574, 383), (1096, 660)), fill="#dde0c9", width=5)
    for top, bottom, thickness in ((398, 409, 3), (430, 455, 5), (489, 535, 9), (592, 660, 14)):
        draw.line((537, top, 537, bottom), fill="#e4dbac", width=thickness)

    signs = (("bar", 86, 233, 137, 2), ("50", 265, 286, 96, -4),
             ("up", 891, 193, 145, 4), ("cross", 748, 268, 94, -3))
    for symbol, x, y, side, turn in signs:
        pole = x + side // 2
        bottom = y + round(side * 1.72)
        draw.line((pole, y + side // 2, pole, bottom), fill="#697976", width=9)
        draw.line((pole - 2, y + side // 2, pole - 2, bottom), fill="#cbd3c8", width=3)
        sign = sign_image(symbol, 0.97, turn, narrow=True)
        sign.thumbnail((side, side), Image.Resampling.LANCZOS)
        image.paste(sign, (x, y), sign)
    return image


# Detection and result rendering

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


def draw_detections(image: Image.Image, detections: list[Detection], *,
                    unclassified: Sequence[Box] = (), detailed: bool = False) -> Image.Image:
    result = image.copy()
    draw = ImageDraw.Draw(result)
    line = max(2, min(image.size) // 250)
    typeface = font(max(11, min(30, min(image.size) // 33)))
    for left, top, right, bottom in unclassified:
        draw.rectangle((left, top, right - 1, bottom - 1), outline="#82969b", width=line)
    for index, detection in enumerate(detections, start=1):
        left, top, right, bottom = detection.box
        draw.rectangle((left, top, right - 1, bottom - 1), outline=BOX_COLOR, width=line)
        text = f"{index}  {detection.code}  {detection.score:.0%}"
        if detailed and len(detections) <= 6:
            description = f"{index} · {detection.name} — {detection.score:.0%}"
            if draw.textlength(description, font=typeface) + 12 <= image.width:
                text = description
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
RED_PIXEL, BLUE_PIXEL, PALE_PIXEL, DARK_PIXEL = 1, 2, 3, 4


def describe_patch(image: Image.Image) -> np.ndarray:
    rgb = np.asarray(image.resize((PATCH_SIZE, PATCH_SIZE), Image.Resampling.BILINEAR))
    red_mask, blue_mask = color_masks(rgb)
    low, high = np.min(rgb, axis=2), np.max(rgb, axis=2)
    luma = np.mean(rgb, axis=2)
    pale = (low > 75) & (low > high * 0.70)
    dark = luma < min(115, np.percentile(luma[CENTER], 85) * 0.58)
    return np.select((red_mask, blue_mask, dark, pale), (RED_PIXEL, BLUE_PIXEL, DARK_PIXEL, PALE_PIXEL))


@lru_cache(maxsize=1)
def reference_bank() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    patches, ink_colors, sign_indices = [], [], []
    for index, sign in enumerate(SIGNS):
        if sign.symbol == "cross":
            ink = RED_PIXEL
        elif sign.symbol.isdecimal():
            ink = DARK_PIXEL
        else:
            ink = PALE_PIXEL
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
    ink_weights = np.where(inks == DARK_PIXEL, LEADING_DIGIT, 1)
    ink_scores = 2 * np.sum((symbols & observed_ink) * ink_weights, axis=1) / (
        np.sum(symbols * ink_weights, axis=1) + np.sum(observed_ink * ink_weights, axis=1))
    scores = np.zeros(len(SIGNS))
    np.maximum.at(scores, owners, 0.55 * face_scores + 0.45 * ink_scores)
    # P.101 has a blank center. Reject other signs with a prominent dark marking.
    if np.mean(patch[CENTER] == DARK_PIXEL) > 0.035:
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


# Model loading and inference

MODEL_DIR = Path(__file__).resolve().parent / "models"
WEIGHTS = MODEL_DIR / "vtsr_int8.onnx"
LABELS = MODEL_DIR / "label-mapping.json"
INPUT_SIZE = 640


def model_ready() -> bool:
    return WEIGHTS.is_file() and LABELS.is_file()


class YoloDetector:
    def __init__(self, weights=WEIGHTS, labels=LABELS):
        if not weights.is_file() or (isinstance(labels, Path) and not labels.is_file()):
            raise ValueError("Thiếu tệp YOLO. Chạy python app.py --download-model để tải mô hình.")
        try:
            import onnxruntime as ort
        except ImportError as error:
            raise ValueError("Cài ONNX Runtime bằng python -m pip install onnxruntime.") from error

        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(weights), sess_options=options, providers=["CPUExecutionProvider"])
        input_info = self.session.get_inputs()[0]
        self.input = input_info.name
        self.input_size = input_info.shape[2] if isinstance(input_info.shape[2], int) else INPUT_SIZE
        names = ast.literal_eval(self.session.get_modelmeta().custom_metadata_map["names"])
        self.codes = [str(names[index]) for index in range(len(names))]
        self.labels = json.loads(labels.read_text(encoding="utf-8")) if isinstance(labels, Path) else labels

    def detect_still_image(self, image: Image.Image, threshold: float) -> list[Detection]:
        detections = self.detect(image, threshold)
        large_area = image.width * image.height * .055

        def is_closeup(detection):
            left, top, right, bottom = detection.box
            return (right - left) * (bottom - top) >= large_area

        if any(is_closeup(item) for item in detections):
            return detections

        # A sign in a close-up can be much larger than signs in the road-scene training images.
        for input_scale in (.5, .3):
            detections.extend(item for item in self.detect(image, threshold, input_scale=input_scale)
                              if is_closeup(item))
        return suppress_overlaps(detections, .45)

    def detect(self, image: Image.Image, threshold: float, *,
               input_scale: float = 1.0) -> list[Detection]:
        ratio = input_scale * min(self.input_size / image.width, self.input_size / image.height)
        width = max(1, round(image.width * ratio))
        height = max(1, round(image.height * ratio))
        offset_x, offset_y = (self.input_size - width) // 2, (self.input_size - height) // 2
        canvas = Image.new("RGB", (self.input_size, self.input_size), (114, 114, 114))
        canvas.paste(image.resize((width, height), Image.Resampling.BILINEAR), (offset_x, offset_y))
        pixels = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / np.float32(255)
        output = self.session.run(None, {self.input: np.ascontiguousarray(pixels)})[0]

        rows = np.squeeze(output, axis=0)
        columns = len(self.codes) + 4
        if rows.ndim == 2 and rows.shape[0] == columns:
            rows = rows.T
        if rows.ndim != 2 or rows.shape[1] != columns:
            raise ValueError(f"Đầu ra ONNX không khớp với mô hình VTSR ({output.shape}).")

        classes = rows[:, 4:].argmax(axis=1)
        scores = rows[np.arange(len(rows)), classes + 4]
        indices = np.flatnonzero((scores >= threshold) & np.all(np.isfinite(rows[:, :4]), axis=1))
        indices = indices[np.argsort(scores[indices])[::-1]][:1500]
        detections = []
        scale_x, scale_y = image.width / width, image.height / height
        for index in indices:
            center_x, center_y, box_width, box_height = rows[index, :4].tolist()
            left = max(0, round((center_x - box_width / 2 - offset_x) * scale_x))
            top = max(0, round((center_y - box_height / 2 - offset_y) * scale_y))
            right = min(image.width, round((center_x + box_width / 2 - offset_x) * scale_x))
            bottom = min(image.height, round((center_y + box_height / 2 - offset_y) * scale_y))
            if right <= left or bottom <= top:
                continue
            code = self.codes[classes[index]]
            detections.append(Detection(code, self.labels.get(code, code), float(scores[index]),
                                        (left, top, right, bottom)))
        return suppress_overlaps(detections, 0.45)


@lru_cache(maxsize=1)
def yolo_detector() -> YoloDetector:
    return YoloDetector()


# Desktop API client

MIME_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def detect_via_api(image: Image.Image, threshold: float, api_url: str,
                   source_path: Path | None = None) -> tuple[list[Detection], Literal["mock", "model"]]:
    import httpx
    from pydantic import ValidationError
    from backend.schemas.detection import DetectionResponse, ErrorResponse

    mime_type = MIME_TYPES.get(source_path.suffix.lower()) if source_path else None
    try:
        with (source_path.open("rb") if mime_type else BytesIO()) as stream:
            if mime_type:
                filename = source_path.name
            else:
                filename = "anh-minh-hoa.jpg" if source_path is None else source_path.with_suffix(".jpg").name
                mime_type = "image/jpeg"
                image.save(stream, format="JPEG", quality=95)
                stream.seek(0)
            response = httpx.post(
                f"{api_url.rstrip('/')}/api/v1/detect",
                params={"threshold": threshold},
                files={"file": (filename, stream, mime_type)},
                timeout=httpx.Timeout(30.0, connect=3.0),
            )
    except httpx.TimeoutException as error:
        raise ValueError(f"API tại {api_url} phản hồi quá thời gian chờ.") from error
    except (httpx.RequestError, httpx.InvalidURL) as error:
        raise ValueError(f"Không kết nối được với API tại {api_url}. Kiểm tra địa chỉ và máy chủ FastAPI.") from error
    except OSError as error:
        raise ValueError(f"Không đọc được ảnh để gửi tới API. {error}") from error

    if not response.is_success:
        try:
            message = ErrorResponse.model_validate_json(response.content).error.message
        except ValidationError:
            message = f"API trả về HTTP {response.status_code}."
        raise ValueError(message)

    try:
        payload = DetectionResponse.model_validate_json(response.content)
    except ValidationError as error:
        raise ValueError("Phản hồi FastAPI không đúng cấu trúc nhận diện.") from error
    width, height = image.size
    if (payload.image.width, payload.image.height) != image.size:
        raise ValueError("Kích thước ảnh trong phản hồi khác ảnh đang hiển thị. Hãy mở lại ảnh.")

    detections = []
    for item in payload.detections:
        left, top, right, bottom = item.box
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise ValueError("API trả về khung nhận diện ngoài ảnh.")
        if item.score >= threshold:
            detections.append(Detection(item.code, item.name, item.score, item.box))
    return detections, payload.mode


# Local model setup

MODEL_RELEASE_URL = "https://huggingface.co/liamxdev/vtsr/resolve/550d5844685059befd78909414baa33202700c87/"
WEIGHTS_SHA256 = "08586b55e8761ba257035a4c1fcd12aeec5ae5206eb737f4fe16029e64c01854"


def download(target, expected_sha=None):
    if expected_sha and target.is_file() and sha256(target.read_bytes()).hexdigest() == expected_sha:
        return
    print(f"Đang tải {target.name}…", flush=True)
    with urlopen(MODEL_RELEASE_URL + target.name, timeout=25) as response:
        content = response.read(8_000_001)
    if len(content) > 8_000_000 or (expected_sha and sha256(content).hexdigest() != expected_sha):
        raise ValueError(f"Tệp {target.name} bị lỗi hoặc không khớp bản phát hành.")
    temporary = NamedTemporaryFile(dir=MODEL_DIR, delete=False)
    temp_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(content)
        temp_path.replace(target)
    finally:
        temp_path.unlink(missing_ok=True)


def download_model():
    MODEL_DIR.mkdir(exist_ok=True)
    try:
        download(WEIGHTS, WEIGHTS_SHA256)
        download(LABELS)
    except (OSError, ValueError) as error:
        raise SystemExit(f"Không tải được mô hình từ Hugging Face. {error}") from None
    print(f"Đã lưu mô hình vào {MODEL_DIR}")



# Desktop interface

def launch(recognize, engine, threshold, defaults):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from PIL import ImageTk

    BG = "#10171e"
    PANEL = "#1a242e"
    CANVAS = "#0c1319"
    BORDER = "#2a3945"
    TEXT = "#f1f5f7"
    MUTED = "#a5b6c2"
    ACCENT = "#ffd45f"
    FONT = "Segoe UI"
    ENGINES = {"Mẫu cục bộ": "templates", "YOLOv8n (ONNX)": "yolo", "API FastAPI": "api"}


    def label(parent, text, size=10, color=TEXT, bold=False, **kwargs):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                        font=(FONT, size, "bold" if bold else "normal"), **kwargs)


    def button(parent, text, command, primary=False):
        return tk.Button(
            parent, text=text, command=command, bg=ACCENT if primary else BORDER,
            fg=BG if primary else TEXT, activebackground="#ffe29c" if primary else "#435969",
            activeforeground=BG if primary else TEXT, disabledforeground="#81939e",
            relief="flat", borderwidth=0, highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ACCENT, padx=14, pady=8, font=(FONT, 10, "bold"),
        )


    class App:
        def __init__(self, root, recognize, engine, threshold, defaults):
            self.root = root
            self.recognize = recognize
            self.defaults = defaults
            self.worker = ThreadPoolExecutor(max_workers=1)
            self.future = None
            self.image = None
            self.source_path = None
            self.photo = None
            self.photo_size = None
            self.name = None
            self.detections = []

            root.title("Traffic AI | Nhận diện biển báo giao thông")
            root.configure(bg=BG)
            root.geometry("1190x760")
            root.minsize(900, 640)
            root.protocol("WM_DELETE_WINDOW", self.close)
            root.bind("<Control-o>", lambda event: self.open_image())
            root.bind("<Control-s>", lambda event: self.save_image())

            header = tk.Frame(root, bg=BG)
            header.pack(fill="x", padx=28, pady=(22, 18))
            label(header, "TRAFFIC AI", 10, ACCENT, True).pack(anchor="w")
            label(header, "Nhận diện biển báo giao thông", 24, bold=True).pack(anchor="w", pady=(2, 2))
            label(header, "Phát hiện vị trí và loại biển báo trong ảnh.", 11, MUTED).pack(anchor="w")

            body = tk.Frame(root, bg=BG)
            body.pack(fill="both", expand=True, padx=28, pady=(0, 24))
            body.columnconfigure(0, weight=1)
            body.rowconfigure(0, weight=1)
            workspace = tk.Frame(body, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
            workspace.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
            side = tk.Frame(body, bg=PANEL, width=368, highlightbackground=BORDER, highlightthickness=1)
            side.grid(row=0, column=1, sticky="nsew")
            side.pack_propagate(False)

            toolbar = tk.Frame(workspace, bg=PANEL)
            toolbar.pack(fill="x", padx=15, pady=(13, 11))
            self.open_button = button(toolbar, "Mở ảnh…", self.open_image, primary=True)
            self.open_button.pack(side="left")
            self.sample_button = button(toolbar, "Ảnh mẫu", self.open_sample)
            self.sample_button.pack(side="left", padx=(8, 0))
            self.save_button = button(toolbar, "Lưu kết quả…", self.save_image)
            self.save_button.pack(side="right")

            self.preview = tk.Canvas(workspace, bg=CANVAS, highlightthickness=0, takefocus=False)
            self.preview.pack(fill="both", expand=True, padx=15)
            self.preview.bind("<Configure>", lambda event: self.render_preview())
            self.file_info = label(workspace, "", 9, MUTED, anchor="w")
            self.file_info.pack(fill="x", padx=16, pady=(8, 12))

            label(side, "Thiết lập", 15, bold=True).pack(anchor="w", padx=17, pady=(14, 8))
            label(side, "Bộ nhận diện", 10, MUTED).pack(anchor="w", padx=17)

            style = ttk.Style(root)
            style.theme_use("clam")
            style.configure("TCombobox", fieldbackground=CANVAS, foreground=TEXT,
                            background=BORDER, arrowcolor=TEXT, bordercolor=BORDER, padding=5)
            style.map("TCombobox", fieldbackground=[("readonly", CANVAS)],
                      foreground=[("readonly", TEXT)], selectbackground=[("readonly", CANVAS)],
                      selectforeground=[("readonly", TEXT)])
            style.configure("Treeview", background=CANVAS, fieldbackground=CANVAS,
                            foreground=TEXT, rowheight=30, font=(FONT, 9), borderwidth=0)
            style.map("Treeview", background=[("selected", BORDER)], foreground=[("selected", ACCENT)])
            style.configure("Treeview.Heading", background=BORDER, foreground=TEXT, font=(FONT, 9, "bold"))

            self.engine = ttk.Combobox(side, values=tuple(ENGINES), state="readonly", font=(FONT, 10))
            self.engine.set(next(name for name, key in ENGINES.items() if key == engine))
            self.engine.pack(fill="x", padx=17, pady=(4, 8))
            self.engine.bind("<<ComboboxSelected>>", self.change_engine)
            self.engine_info = label(side, "", 9, MUTED, justify="left", wraplength=328)
            self.engine_info.pack(anchor="w", padx=17)

            self.score_label = label(side, "", 10, MUTED)
            self.score_label.pack(anchor="w", padx=17, pady=(13, 0))
            self.slider = tk.Scale(side, from_=1, to=100, orient="horizontal",
                                   showvalue=False, bg=PANEL, fg=TEXT, troughcolor=BORDER,
                                   activebackground=ACCENT, borderwidth=0, highlightthickness=0,
                                   command=self.change_threshold)
            self.slider.set(round(threshold * 100))
            self.slider.pack(fill="x", padx=16)

            self.run_button = button(side, "Nhận diện", self.run_detection, primary=True)
            self.run_button.pack(fill="x", padx=17, pady=(8, 14))
            tk.Frame(side, bg=BORDER, height=1).pack(fill="x", padx=17)
            self.result_title = label(side, "Kết quả", 15, bold=True)
            self.result_title.pack(anchor="w", padx=17, pady=(11, 2))
            self.status = label(side, "", 9, MUTED, justify="left", wraplength=328)
            self.status.pack(anchor="w", padx=17, pady=(0, 9))

            table = tk.Frame(side, bg=CANVAS, highlightbackground=BORDER, highlightthickness=1)
            table.pack(fill="both", expand=True, padx=17, pady=(0, 16))
            self.results = ttk.Treeview(table, columns=("code", "name", "score"), show="headings",
                                        selectmode="browse", height=4)
            self.results.heading("code", text="Mã biển", anchor="w")
            self.results.heading("name", text="Tên biển báo", anchor="w")
            self.results.heading("score", text="Điểm", anchor="e")
            self.results.column("code", width=67, minwidth=64, stretch=False)
            self.results.column("name", width=193, minwidth=90)
            self.results.column("score", width=48, minwidth=46, stretch=False, anchor="e")
            self.results.bind("<<TreeviewSelect>>", self.select_detection)
            scrollbar = ttk.Scrollbar(table, orient="vertical", command=self.results.yview)
            self.results.configure(yscrollcommand=scrollbar.set)
            scrollbar.pack(side="right", fill="y")
            self.results.pack(side="left", fill="both", expand=True)

            self.update_engine_info()
            self.change_threshold()
            self.open_sample(auto_detect=engine in ("templates", "api") or model_ready())

        def update_engine_info(self):
            engine = ENGINES[self.engine.get()]
            if engine == "templates":
                text = "12 mẫu biển tròn. Xử lý trực tiếp trên máy."
            elif engine == "api":
                text = "Gửi ảnh tới FastAPI. Chế độ xử lý sẽ hiện khi có phản hồi."
            elif model_ready():
                text = "VTSR · 56 lớp biển báo Việt Nam."
            else:
                text = "Chưa có trọng số. Chạy python app.py --download-model."
            self.engine_info.configure(text=text)

        def change_engine(self, _event):
            self.update_engine_info()
            self.slider.set(round(self.defaults[ENGINES[self.engine.get()]] * 100))
            self.change_threshold()
            self.set_results([], "Bấm Nhận diện để chạy bộ nhận diện đã chọn.")

        def change_threshold(self, _value=None):
            engine = ENGINES[self.engine.get()]
            metric = "Điểm khớp tối thiểu" if engine == "templates" else "Độ tin cậy tối thiểu"
            self.score_label.configure(text=f"{metric}  {self.slider.get()}%")

        def open_image(self):
            if self.future:
                return
            path = filedialog.askopenfilename(parent=self.root, title="Chọn ảnh biển báo",
                                              filetypes=[("Ảnh", "*.jpg *.jpeg *.png *.webp *.bmp")])
            if path:
                path = Path(path)
                try:
                    image = load_image(path)
                except ValueError as error:
                    messagebox.showerror("Lỗi mở ảnh", str(error), parent=self.root)
                    return
                self.set_image(image, path.name, path)
                self.run_detection()

        def open_sample(self, auto_detect=True):
            self.set_image(sample_image(), "Ảnh minh họa tích hợp")
            if auto_detect:
                self.run_detection()

        def set_image(self, image, name, source_path=None):
            self.image = image
            self.source_path = source_path
            self.name = name
            self.photo_size = None
            self.file_info.configure(text=f"{name}  ·  {image.width} × {image.height} px")
            self.set_results([], "Đã mở ảnh.")

        def set_results(self, detections, status):
            self.detections = detections
            self.result_title.configure(text=f"Kết quả  ({len(detections)})" if detections else "Kết quả")
            self.status.configure(text=status)
            self.results.delete(*self.results.get_children())
            for index, detection in enumerate(detections):
                self.results.insert("", "end", iid=str(index),
                                    values=(detection.code, detection.name, f"{detection.score:.0%}"))
            self.save_button.configure(state="normal" if detections else "disabled")
            self.render_preview()

        def run_detection(self):
            if self.future or self.image is None:
                return
            self.update_engine_info()
            self.set_results([], "Đang nhận diện…")
            self.set_processing(True)
            self.future = self.worker.submit(self.recognize, self.image, ENGINES[self.engine.get()],
                                             self.slider.get() / 100, self.source_path)
            self.root.after(35, self.collect_results)

        def set_processing(self, running):
            state = "disabled" if running else "normal"
            for control in (self.open_button, self.sample_button, self.run_button, self.slider):
                control.configure(state=state)
            self.engine.configure(state="disabled" if running else "readonly")

        def collect_results(self):
            if not self.future.done():
                self.root.after(35, self.collect_results)
                return
            try:
                detections, mode = self.future.result()
            except Exception as error:
                self.set_results([], "Lỗi nhận diện.")
                messagebox.showerror("Lỗi nhận diện", str(error), parent=self.root)
            else:
                if mode == "mock":
                    self.engine_info.configure(text="FastAPI · Kết quả giả lập.")
                elif mode == "model":
                    self.engine_info.configure(text="FastAPI · Kết quả từ mô hình nhận diện.")
                self.set_results(detections, "Chọn một dòng để làm nổi bật vị trí." if detections
                                 else "Không tìm thấy biển báo đạt ngưỡng đã chọn.")
            finally:
                self.future = None
                self.set_processing(False)

        def render_preview(self):
            if self.image is None:
                return
            width, height = self.preview.winfo_width(), self.preview.winfo_height()
            factor = min((width - 12) / self.image.width, (height - 12) / self.image.height)
            if factor <= 0:
                return
            size = max(1, round(self.image.width * factor)), max(1, round(self.image.height * factor))
            if size != self.photo_size:
                scaled = self.image.resize(size, Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(scaled, master=self.root)
                self.photo_size = size
            x, y = (width - size[0]) // 2, (height - size[1]) // 2
            self.preview.delete("all")
            self.preview.create_image(x, y, anchor="nw", image=self.photo)
            selected = self.results.selection()
            for index, detection in enumerate(self.detections):
                left, top, right, bottom = detection.box
                left, right = x + left * factor, x + right * factor
                top, bottom = y + top * factor, y + bottom * factor
                active = str(index) in selected
                color = "#f9fcff" if active else BOX_COLOR
                self.preview.create_rectangle(left, top, right, bottom, outline=color, width=3 if active else 2)
                tag_top = max(y, top - 21)
                tag_left = max(x, min(left, x + size[0] - 79))
                self.preview.create_rectangle(tag_left, tag_top, tag_left + 79, tag_top + 21, fill=color, width=0)
                self.preview.create_text(tag_left + 5, tag_top + 10, anchor="w", fill=BG,
                                         font=(FONT, 9, "bold"), text=f"{index + 1} · {detection.code}")

        def select_detection(self, _event):
            selection = self.results.selection()
            if selection:
                detected = self.detections[int(selection[0])]
                self.status.configure(text=f"{detected.code} · {detected.name} · {detected.score:.0%}")
            self.render_preview()

        def save_image(self):
            if self.future or not self.detections:
                return
            path = filedialog.asksaveasfilename(parent=self.root, title="Lưu ảnh kết quả",
                                                defaultextension=".png", filetypes=[("Ảnh PNG", "*.png")],
                                                initialfile=f"{Path(self.name).stem}-ket-qua.png")
            if path:
                try:
                    draw_detections(self.image, self.detections).save(path)
                except (OSError, ValueError) as error:
                    messagebox.showerror("Lỗi lưu ảnh", str(error), parent=self.root)
                else:
                    self.status.configure(text=f"Đã lưu {Path(path).name}")

        def close(self):
            self.worker.shutdown(wait=False, cancel_futures=True)
            self.root.destroy()

    root = tk.Tk()
    App(root, recognize, engine, threshold, defaults)
    root.mainloop()


# Command-line entry point

THRESHOLDS = {"templates": 0.76, "yolo": 0.25, "api": 0.25}
DEFAULT_API_URL = "http://127.0.0.1:8000"


def recognize(image, engine, threshold):
    detections, _ = recognize_with_mode(image, engine, threshold)
    return detections


def recognize_with_mode(image, engine, threshold, source_path=None, *, api_url=DEFAULT_API_URL):
    if engine == "api":
        return detect_via_api(image, threshold, api_url, source_path)
    detector = yolo_detector() if engine == "yolo" else TemplateDetector()
    return detector.detect(image, threshold), None


def main():
    parser = argparse.ArgumentParser(description="Nhận diện biển báo giao thông Việt Nam từ ảnh.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--image", type=Path, help="Đường dẫn đến ảnh đầu vào.")
    source.add_argument("--sample", action="store_true", help="Nhận diện trong ảnh minh họa tích hợp.")
    source.add_argument("--download-model", action="store_true", help="Tải mô hình ONNX dùng cục bộ.")
    parser.add_argument("--engine", choices=tuple(THRESHOLDS), default="templates")
    parser.add_argument("--api-url", default=os.getenv("TRAFFIC_API_URL", DEFAULT_API_URL),
                        help="Địa chỉ gốc của FastAPI, mặc định http://127.0.0.1:8000.")
    parser.add_argument("--threshold", type=float, help="Điểm tối thiểu từ 0 đến 1.")
    parser.add_argument("--output", type=Path, help="Đường dẫn lưu ảnh có khung đánh dấu.")
    args = parser.parse_args()
    if args.download_model:
        download_model()
        return
    threshold = THRESHOLDS[args.engine] if args.threshold is None else args.threshold
    if not 0 < threshold <= 1:
        parser.error("--threshold phải lớn hơn 0 và nhỏ hơn hoặc bằng 1.")
    run = partial(recognize_with_mode, api_url=args.api_url)

    if args.image or args.sample:
        try:
            image = sample_image() if args.sample else load_image(args.image)
            detections, mode = run(image, args.engine, threshold, args.image)
            if args.output:
                draw_detections(image, detections).save(args.output)
        except Exception as error:
            parser.exit(1, f"Lỗi nhận diện. {error}\n")
        if mode is not None:
            print(f"API mode: {mode}", file=sys.stderr)
        print(json.dumps([asdict(detection) for detection in detections], ensure_ascii=False, indent=2))
        return

    if args.output:
        parser.error("--output cần --image hoặc --sample.")
    launch(run, args.engine, threshold, THRESHOLDS)


if __name__ == "__main__":
    main()
