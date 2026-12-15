"""Shared YOLO paths, annotation checks and image fingerprints."""

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml
from PIL import Image


AI_DIR = Path(__file__).resolve().parent
DATASET_DIR = AI_DIR / "datasets"
CLASSES_FILE = AI_DIR / "classes.json"
SOURCE_DIR = AI_DIR / "raw" / "vnts-v8" / "archive"
SPLITS = ("train", "val", "test")
RATIOS = (0.70, 0.20, 0.10)
IMAGE_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


def load_classes(path: Path) -> list[dict]:
    classes = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(classes, list) or not classes:
        raise ValueError(f"{path}: cần danh sách lớp.")
    for index, item in enumerate(classes):
        if not isinstance(item, dict) or type(item.get("class_id")) is not int or item["class_id"] != index:
            raise ValueError(f"{path}: class_id phải liên tục từ 0.")
        if any(not isinstance(item.get(key), str) or not item[key].strip() for key in ("code", "name_vi", "yolo_name", "source_code")):
            raise ValueError(f"{path}: thiếu thông tin lớp {index}.")
    for key in ("yolo_name", "source_code"):
        if len({item[key] for item in classes}) != len(classes):
            raise ValueError(f"{path}: {key} bị trùng.")
    return classes


def dump_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def yolo_config(classes: list[dict]) -> dict:
    # Ultralytics resolves the split paths from the YAML's parent when path is omitted.
    return {**{split: f"images/{split}" for split in SPLITS},
            "names": {item["class_id"]: item["yolo_name"] for item in classes}}


def check_config(root: Path, classes: list[dict]) -> None:
    path = root / "data.yaml"
    try:
        config = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: {error}") from error
    expected = yolo_config(classes)
    if not isinstance(config, dict) or any(config.get(key) != value for key, value in expected.items()):
        raise ValueError(f"{path}: đường dẫn các tập hoặc thứ tự lớp không khớp.")
    if config.get("nc", len(classes)) != len(classes):
        raise ValueError(f"{path}: nc không khớp số lớp.")
    if config.get("path") and Path(config["path"]).resolve() != root.resolve():
        raise ValueError(f"{path}: path không trỏ tới thư mục dữ liệu.")


def index_files(directory: Path, extensions: set[str]) -> dict[str, Path]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Thiếu thư mục {directory}")
    files = {}
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.suffix.lower() in extensions:
            key = path.stem.casefold()
            if key in files:
                raise ValueError(f"Trùng tên ảnh/nhãn: {files[key]} và {path}")
            files[key] = path
    return files


@dataclass(frozen=True, order=True)
class Box:
    class_id: int
    x: float
    y: float
    width: float
    height: float

    @property
    def corners(self) -> tuple[float, float, float, float]:
        return (self.x - self.width / 2, self.y - self.height / 2,
                self.x + self.width / 2, self.y + self.height / 2)

    def yolo_row(self) -> str:
        return f"{self.class_id} {self.x:.9f} {self.y:.9f} {self.width:.9f} {self.height:.9f}"


def parse_box(line: str, class_count: int, clip: float = 0.0) -> tuple[Box, bool]:
    fields = line.split()
    if len(fields) != 5:
        raise ValueError("Cần 5 trường class_id x_center y_center width height.")
    if not fields[0].isascii() or not fields[0].isdigit():
        raise ValueError("class_id phải là số nguyên không âm.")
    class_id = int(fields[0])
    if not 0 <= class_id < class_count:
        raise ValueError(f"class_id {class_id} ngoài danh sách lớp.")
    try:
        x, y, width, height = map(float, fields[1:])
    except ValueError as error:
        raise ValueError("Tọa độ phải là số.") from error
    if not all(math.isfinite(value) and 0 <= value <= 1 for value in (x, y, width, height)):
        raise ValueError("Tọa độ phải hữu hạn và nằm trong [0, 1].")
    if width <= 0 or height <= 0:
        raise ValueError("Chiều rộng và chiều cao phải lớn hơn 0.")

    box = Box(class_id, x, y, width, height)
    left, top, right, bottom = box.corners
    overflow = max(-left, -top, right - 1, bottom - 1)
    if overflow > max(clip, 1e-9):
        raise ValueError("Khung giới hạn vượt mép ảnh.")
    if clip and overflow > 0:
        left, top, right, bottom = max(left, 0), max(top, 0), min(right, 1), min(bottom, 1)
        box = Box(class_id, (left + right) / 2, (top + bottom) / 2, right - left, bottom - top)
        return box, overflow > 1e-9
    return box, False


def read_labels(path: Path, class_count: int) -> list[Box]:
    boxes = set()
    for number, row in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not row.strip():
            continue
        try:
            box, _ = parse_box(row, class_count)
        except ValueError as error:
            raise ValueError(f"Dòng {number}: {error}") from error
        if box in boxes:
            raise ValueError(f"Dòng {number}: khung nhãn bị trùng.")
        boxes.add(box)
    if not boxes:
        raise ValueError("Nhãn rỗng.")
    return sorted(boxes)


@dataclass(frozen=True)
class Fingerprint:
    digest: str
    aspect: float
    dhash: int
    thumbnail: np.ndarray


def fingerprint(path: Path) -> Fingerprint:
    with Image.open(path) as image:
        if image.format != IMAGE_FORMATS[path.suffix.lower()] or min(image.size) < 10:
            raise ValueError("Định dạng hoặc kích thước ảnh không hợp lệ.")
        if image.getexif().get(274, 1) != 1:
            raise ValueError("Ảnh có hướng EXIF cần được chuẩn hóa cùng với nhãn.")
        image.verify()
    if path.suffix.lower() in (".jpg", ".jpeg"):
        with path.open("rb") as file:
            file.seek(-2, 2)
            if file.read() != b"\xff\xd9":
                raise ValueError("JPEG thiếu dấu kết thúc.")
    with Image.open(path) as image:
        rgb = image.convert("RGB")
        digest = hashlib.sha256(f"{rgb.width}x{rgb.height}:".encode("ascii"))
        digest.update(rgb.tobytes())
        thumb = rgb.resize((32, 32), Image.Resampling.BILINEAR)
        small = np.asarray(thumb.convert("L").resize((9, 8), Image.Resampling.BILINEAR))
        bits = np.packbits(small[:, 1:] > small[:, :-1])
        return Fingerprint(digest.hexdigest(), rgb.width / rgb.height,
                           int.from_bytes(bits.tobytes(), "big"), np.asarray(thumb, dtype=np.int16))


def thumbnail_difference(first: Fingerprint, second: Fingerprint) -> float:
    return float(np.abs(first.thumbnail - second.thumbnail).mean())


def similar_frames(first: Fingerprint, second: Fingerprint) -> bool:
    return (abs(first.aspect - second.aspect) <= 0.03
            and (first.dhash ^ second.dhash).bit_count() <= 7
            and thumbnail_difference(first, second) <= 20)
