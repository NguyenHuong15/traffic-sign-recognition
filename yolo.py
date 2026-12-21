import ast
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
from PIL import Image

from detector import Detection, suppress_overlaps


MODEL_DIR = Path(__file__).resolve().parent / "models"
WEIGHTS = MODEL_DIR / "vtsr_int8.onnx"
LABELS = MODEL_DIR / "label-mapping.json"
INPUT_SIZE = 640


def model_ready() -> bool:
    return WEIGHTS.is_file() and LABELS.is_file()


class YoloDetector:
    def __init__(self, weights=WEIGHTS, labels=LABELS):
        if not weights.is_file() or (isinstance(labels, Path) and not labels.is_file()):
            raise ValueError("Thiếu tệp YOLO. Chạy python download_model.py để tải mô hình.")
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
