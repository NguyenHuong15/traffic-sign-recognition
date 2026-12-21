"""Predict on one image with a train checkpoint or an exported ONNX model."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from threading import Lock

from detector import Detection, draw_detections, load_image


class CheckpointDetector:
    def __init__(self, model_path):
        from ultralytics import YOLO

        classes = json.loads(Path(__file__).with_name("classes.json").read_text(encoding="utf-8"))
        self.labels = {row["yolo_name"]: row["name_vi"] for row in classes}
        self.model = YOLO(model_path)
        self.image_size = self.model.overrides.get("imgsz", 320)
        self.lock = Lock()

    def detect(self, image, threshold):
        with self.lock:
            result = self.model.predict(image, imgsz=self.image_size, conf=threshold, device="cpu", verbose=False)[0]
            boxes = result.boxes.data.cpu().tolist()
        detected = []
        for x1, y1, x2, y2, score, class_id in boxes:
            code = result.names[int(class_id)]
            left, top = max(0, round(x1)), max(0, round(y1))
            right, bottom = min(image.width, round(x2)), min(image.height, round(y2))
            if left < right and top < bottom:
                detected.append(Detection(code, self.labels.get(code, code), score, (left, top, right, bottom)))
        return detected


def main():
    from .inference import get_detector

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--model", type=Path, default=Path("ai/weights/vnts-v2.onnx"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--threshold", type=float, default=.25)
    args = parser.parse_args()
    with load_image(args.image) as image:
        detections = get_detector(args.model).detect(image, args.threshold)
        if args.output:
            with draw_detections(image, detections) as result:
                result.save(args.output)
    print(json.dumps([asdict(item) for item in detections], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
