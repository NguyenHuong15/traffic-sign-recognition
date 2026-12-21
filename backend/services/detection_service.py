"""Run the shared ONNX detector for FastAPI requests."""

import logging
from threading import Lock

from fastapi import HTTPException
from PIL import Image

from ..core.config import settings
from ..schemas.detection import Detection


logger = logging.getLogger(__name__)
model_lock = Lock()


def normalize_code(code: str) -> str:
    return code if "." in code else code.replace("-", ".", 1)


def detect_with_vtsr(image: Image.Image, threshold: float, *, try_closeup: bool) -> list[Detection]:
    from ai.inference import get_detector, vnts_labels
    from yolo import model_ready

    if not model_ready():
        return []
    try:
        with model_lock:
            model = get_detector()
        labels = vnts_labels()
        # The smaller view can recover close-up signs that fill most of the image.
        input_scales = (1.0, .4) if try_closeup else (1.0,)
        for input_scale in input_scales:
            detections = []
            for result in model.detect(image, threshold, input_scale=input_scale):
                code = normalize_code(result.code)
                if code in labels:
                    detections.append(Detection(code=code, name=labels[code],
                                                score=result.score, box=result.box))
            if detections:
                return detections
    except Exception:
        logger.exception("VTSR fallback inference failed")
    return []


def detect_with_model(image: Image.Image, threshold: float, *,
                      still_image: bool = False) -> list[Detection]:
    try:
        # Keep the model dependencies optional when the backend runs in mock mode.
        from ai.inference import get_detector
        from yolo import YoloDetector

        with model_lock:
            model = get_detector(settings.model_path)
        if still_image and isinstance(model, YoloDetector):
            results = model.detect_still_image(image, threshold)
        else:
            results = model.detect(image, threshold)
    except Exception as error:
        logger.exception("Traffic sign inference failed")
        raise HTTPException(503, detail={
            "code": "model_unavailable",
            "message": "Không chạy được mô hình. Kiểm tra trọng số và thư viện suy luận trên máy chủ.",
        }) from error

    detections = [
        Detection(code=normalize_code(result.code),
                  name=result.name, score=result.score, box=result.box)
        for result in results
    ]
    if still_image and settings.model_path is not None:
        from detector import box_iou

        # Use the trained model's class for overlaps and admit only stronger extra boxes.
        fallback_threshold = max(threshold, .50) if detections else threshold
        supplemental = detect_with_vtsr(image, fallback_threshold, try_closeup=not detections)
        for item in supplemental:
            if all(box_iou(item.box, existing.box) < .45 for existing in detections):
                detections.append(item)
        detections.sort(key=lambda item: item.score, reverse=True)
    return detections


def detect_pixels(image, threshold, *, still_image: bool = False):
    if settings.detection_mode == "model":
        return detect_with_model(image, threshold, still_image=still_image)
    if threshold > 0.95:
        return []
    left, top = image.width // 4, image.height // 4
    return [Detection(code="P.102", name="Cấm đi ngược chiều", score=0.95,
                      box=(left, top, image.width - left, image.height - top))]
