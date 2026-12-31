"""Use the exported VNTS model or the installed VTSR ONNX model."""

from functools import lru_cache
import json
from pathlib import Path
from app import Detection, YoloDetector, yolo_detector


EXPANSION_WEIGHTS = Path(__file__).with_name("weights") / "vnts-expansion.onnx"
PHOTO_YOLO_WEIGHTS = Path(__file__).with_name("weights") / "vnts-yolo11m-v6.onnx"


class RefinedDetector(YoloDetector):
    """Apply the trained crop classifier after class-agnostic YOLO suppression."""

    def __init__(self, weights, labels, settings):
        super().__init__(weights, labels)
        self.settings = settings

    def detect(self, image, threshold, *, input_scale=1.0):
        from .refiner import combine, evidence

        items = super().detect(image, min(threshold, .015), input_scale=input_scale)
        results = []
        for item in items:
            vote = evidence(image, item.code, item.score, item.box)
            code, score = combine(item.code, item.score, vote, **self.settings)
            if score >= threshold:
                results.append(Detection(code, item.name, score, item.box))
        return sorted(results, key=lambda item: -item.score)


@lru_cache(maxsize=1)
def vnts_labels():
    classes = json.loads(Path(__file__).with_name("classes.json").read_text(encoding="utf-8"))
    return {row["yolo_name"]: row["name_vi"] for row in classes}


@lru_cache(maxsize=1)
def full_vnts_labels():
    path = Path(__file__).with_name("full_classes.json")
    if not path.is_file():
        return {}
    classes = json.loads(path.read_text(encoding="utf-8"))
    return {row["yolo_name"]: row["name_vi"] for row in classes}


@lru_cache(maxsize=1)
def expansion_classes():
    classes = json.loads(Path(__file__).with_name("expansion_classes.json").read_text(encoding="utf-8"))
    return {row["yolo_name"]: row for row in classes}


@lru_cache(maxsize=1)
def expansion_catalog():
    return {code: row for code, row in expansion_classes().items() if "min_score" in row}


def traffic_sign_labels():
    return full_vnts_labels() | vnts_labels() | {code: row["name_vi"] for code, row in expansion_classes().items()}


@lru_cache(maxsize=1)
def get_expansion_detector():
    labels = {code: row["name_vi"] for code, row in expansion_catalog().items()}
    return YoloDetector(EXPANSION_WEIGHTS, labels)


@lru_cache(maxsize=1)
def get_photo_yolo_detector():
    return YoloDetector(PHOTO_YOLO_WEIGHTS, {})


@lru_cache(maxsize=2)
def get_detector(model_path: Path | None = None):
    if model_path is None:
        return yolo_detector()
    if model_path.suffix.lower() == ".pt":
        from .predict import CheckpointDetector

        return CheckpointDetector(model_path)
    if model_path.name == "vnts-31-yolo11m.onnx":
        from .refiner import WEIGHTS

        settings = WEIGHTS.with_suffix(".json")
        if WEIGHTS.is_file() and settings.is_file():
            return RefinedDetector(model_path, traffic_sign_labels(), json.loads(settings.read_text()))
    return YoloDetector(model_path, traffic_sign_labels())
