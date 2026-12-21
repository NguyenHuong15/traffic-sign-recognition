"""Run the shared ONNX detector for FastAPI requests."""

import logging
from threading import Lock

from fastapi import HTTPException
from PIL import Image

from ..core.config import settings
from ..schemas.detection import Detection


logger = logging.getLogger(__name__)
model_lock = Lock()


def detect_with_model(image: Image.Image, threshold: float) -> list[Detection]:
    try:
        # Keep the model dependencies optional when the backend runs in mock mode.
        from ai.inference import get_detector

        with model_lock:
            model = get_detector(settings.model_path)
        results = model.detect(image, threshold)
    except Exception as error:
        logger.exception("Traffic sign inference failed")
        raise HTTPException(503, detail={
            "code": "model_unavailable",
            "message": "Không chạy được mô hình. Kiểm tra trọng số và thư viện suy luận trên máy chủ.",
        }) from error
    return [
        Detection(code=result.code if "." in result.code else result.code.replace("-", ".", 1),
                  name=result.name, score=result.score, box=result.box)
        for result in results
    ]


def detect_pixels(image, threshold):
    if settings.detection_mode == "model":
        return detect_with_model(image, threshold)
    if threshold > 0.95:
        return []
    left, top = image.width // 4, image.height // 4
    return [Detection(code="P.102", name="Cấm đi ngược chiều", score=0.95,
                      box=(left, top, image.width - left, image.height - top))]
