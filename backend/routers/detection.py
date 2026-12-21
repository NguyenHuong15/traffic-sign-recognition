"""Image detection API for mock and ONNX inference."""

from base64 import b64encode
from io import BytesIO
import logging
from typing import Annotated

from fastapi import APIRouter, File, Query, UploadFile

from ..core.config import settings
from ..core.dependencies import Db, OptionalUser
from ..schemas.detection import DetectionResponse, ErrorResponse
from ..services.detection_service import detect_image, detect_pixels
from ..services.file_service import validate_image
from ..services.history_service import enrich_results, save_session


logger = logging.getLogger(__name__)
router = APIRouter(tags=["Nhận diện"])
ImageFile = Annotated[UploadFile, File(description="Một ảnh tĩnh JPEG, PNG hoặc WebP.")]
Threshold = Annotated[float, Query(gt=0, le=1, description="Độ tin cậy tối thiểu.")]


@router.post(
    "/api/v1/detect",
    response_model=DetectionResponse,
    summary="Nhận diện biển báo từ ảnh",
    max_body_size=settings.max_upload_bytes + 64 * 1024,
    form_limits={"max_files": 1, "max_fields": 0},
    responses={
        400: {"model": ErrorResponse, "description": "Yêu cầu multipart không hợp lệ."},
        413: {"model": ErrorResponse, "description": "Ảnh quá dung lượng hoặc quá số pixel cho phép."},
        415: {"model": ErrorResponse, "description": "Kiểu nội dung hoặc định dạng ảnh không được hỗ trợ."},
        422: {"model": ErrorResponse, "description": "Ảnh hoặc ngưỡng nhận diện không hợp lệ."},
        503: {"model": ErrorResponse, "description": "Mô hình ONNX chưa sẵn sàng hoặc suy luận thất bại."},
    },
)
def detect(
    file: ImageFile, db: Db, user: OptionalUser, threshold: Threshold = 0.25,
) -> DetectionResponse:
    return process(file, db, user, threshold, annotated=False)


@router.post("/api/detect/image", response_model=DetectionResponse,
             max_body_size=settings.max_upload_bytes + 64 * 1024,
             form_limits={"max_files": 1, "max_fields": 0})
def web_image(file: ImageFile, db: Db, user: OptionalUser, threshold: Threshold = 0.25):
    return process(file, db, user, threshold, annotated=True)


def process(file, db, user, threshold, annotated):
    image, pixels = validate_image(file, settings, keep_pixels=annotated or settings.detection_mode == "model")
    rendered = None
    unclassified = []
    if pixels is None:
        detections = detect_pixels(image, threshold)
    else:
        with pixels:
            detections, unclassified = detect_image(pixels, threshold)
            if annotated:
                from app import Detection as LocalDetection, draw_detections

                rows = [LocalDetection(item.code, item.name, item.score, item.box) for item in detections]
                with (draw_detections(pixels, rows, unclassified=unclassified, detailed=True) as result,
                      BytesIO() as stream):
                    result.save(stream, format="JPEG", quality=90)
                    rendered = "data:image/jpeg;base64," + b64encode(stream.getvalue()).decode("ascii")
    enrich_results(db, detections)
    history = save_session(db, user.id if user else None, "image", image.filename, settings.detection_mode, detections)
    return DetectionResponse(mode=settings.detection_mode, image=image, detections=detections,
                             unclassified=unclassified, history_id=history, annotated_image=rendered)


@router.get("/api/model/info")
def model_info():
    from ai.image_signs import STOP_CODE, STOP_WEIGHTS
    from ai.inference import EXPANSION_WEIGHTS, PHOTO_YOLO_WEIGHTS, expansion_catalog, get_detector
    from ai.photo_signs import PHOTO_SIGN_NAMES
    from app import model_ready

    available = settings.model_path.is_file() if settings.model_path else model_ready()
    classes = 23 if settings.model_path else 56
    if settings.detection_mode == "model" and available:
        try:
            classes = len(get_detector(settings.model_path).codes)
        except Exception:
            logger.exception("Unable to load the configured traffic sign model")
            available = False
    additional = []
    if settings.detection_mode == "model" and available:
        if STOP_WEIGHTS.is_file():
            additional.append(STOP_CODE)
        if EXPANSION_WEIGHTS.is_file():
            additional.extend(expansion_catalog())
        additional.extend(PHOTO_SIGN_NAMES)
    return {"mode": settings.detection_mode,
            "model": settings.model_path.name if settings.model_path else "VTSR YOLOv8n ONNX",
            "classes": classes,
            "image_model": settings.image_model_path.name if settings.image_model_path else None,
            "available": available or (settings.model_path is None and settings.detection_mode == "mock"),
            "additional_image_classes": additional,
            "photo_proposal_model": PHOTO_YOLO_WEIGHTS.name if PHOTO_YOLO_WEIGHTS.is_file() else None}
