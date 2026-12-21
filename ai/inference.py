"""Use the exported VNTS model or the installed VTSR ONNX model."""

from functools import lru_cache
import json
from pathlib import Path
from yolo import YoloDetector, yolo_detector


@lru_cache(maxsize=1)
def vnts_labels():
    classes = json.loads(Path(__file__).with_name("classes.json").read_text(encoding="utf-8"))
    return {row["yolo_name"]: row["name_vi"] for row in classes}


@lru_cache(maxsize=2)
def get_detector(model_path: Path | None = None):
    if model_path is None:
        return yolo_detector()
    if model_path.suffix.lower() == ".pt":
        from .predict import CheckpointDetector

        return CheckpointDetector(model_path)
    return YoloDetector(model_path, vnts_labels())
