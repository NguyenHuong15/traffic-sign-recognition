"""Run the shared ONNX detector for FastAPI requests."""

import logging
from threading import Lock

from fastapi import HTTPException
from PIL import Image

from ..core.config import settings
from ..schemas.detection import Detection, DetectionBox


logger = logging.getLogger(__name__)
model_lock = Lock()


def normalize_code(code: str) -> str:
    return code if "." in code else code.replace("-", ".", 1)


def detect_with_vtsr(image: Image.Image, threshold: float, *, try_closeup: bool) -> list[Detection]:
    from ai.inference import get_detector, vnts_labels
    from app import model_ready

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


def detect_stop_signs(image: Image.Image, threshold: float) -> list[Detection]:
    from ai.image_signs import STOP_CODE, STOP_NAME, STOP_WEIGHTS, get_stop_detector, has_stop_face

    if not STOP_WEIGHTS.is_file():
        return []
    try:
        with model_lock:
            model = get_stop_detector()
        return [Detection(code=STOP_CODE, name=STOP_NAME, score=item.score, box=item.box)
                for item in model.detect(image, max(threshold, .55))
                if item.code == "stop sign" and has_stop_face(image, item.box)]
    except Exception:
        logger.exception("STOP sign inference failed")
        return []


def detect_expansion_signs(image: Image.Image, threshold: float) -> list[Detection]:
    from ai.inference import EXPANSION_WEIGHTS, expansion_catalog, get_expansion_detector

    if not EXPANSION_WEIGHTS.is_file():
        return []
    try:
        catalog = expansion_catalog()
        if not catalog:
            return []
        score_floor = max(threshold, min(row["min_score"] for row in catalog.values()))
        with model_lock:
            model = get_expansion_detector()
        return [Detection(code=item.code, name=catalog[item.code]["name_vi"], score=item.score, box=item.box)
                for item in model.detect(image, score_floor)
                if item.code in catalog and item.score >= max(threshold, catalog[item.code]["min_score"])]
    except Exception:
        logger.exception("Expanded VNTS inference failed")
        return []


def merge_detections(detections: list[Detection], supplemental: list[Detection], *,
                     replace_weak: bool = False) -> None:
    from ai.image_signs import STOP_CODE
    from app import box_iou

    for item in supplemental:
        overlaps = [(index, overlap) for index, existing in enumerate(detections)
                    if (overlap := box_iou(item.box, existing.box)) >= .45]
        if not overlaps:
            detections.append(item)
        elif replace_weak and len(overlaps) == 1:
            index, overlap = overlaps[0]
            existing = detections[index]
            # A strong prediction can correct a weak label on the same sign face.
            if overlap >= .65 and item.score >= .80 and existing.score <= .50 and existing.code != STOP_CODE:
                detections[index] = item


def notebook_proposals(image: Image.Image):
    from ai.inference import PHOTO_YOLO_WEIGHTS, get_photo_yolo_detector

    if not PHOTO_YOLO_WEIGHTS.is_file():
        return []
    try:
        with model_lock:
            model = get_photo_yolo_detector()
        return [*model.detect(image, .18), *model.detect(image, .18, input_scale=.5)]
    except Exception:
        logger.exception("YOLO11m photo proposals failed")
        return []


def verify_photo_results(image: Image.Image, detections: list[Detection], threshold: float) -> list[Detection]:
    from ai.image_signs import STOP_CODE, TURN_CODES
    from ai.inference import vnts_labels
    from ai.photo_signs import (PAIRED_VEHICLE_SIGN_NAME, PHOTO_SIGN_NAMES, READABLE_SPEEDS,
                                color_sign_boxes, has_visible_turn_mark, speed_name, verify_face)
    from app import box_iou, suppress_overlaps

    stops = [item for item in detections if item.code == STOP_CODE]
    verified = []
    labels = {**vnts_labels(), **PHOTO_SIGN_NAMES, "P.111": PAIRED_VEHICLE_SIGN_NAME}
    for speed in READABLE_SPEEDS:
        code = f"P.127-{speed}"
        labels.setdefault(code, speed_name(code))
    for item in [*detections, *notebook_proposals(image)]:
        if any(box_iou(item.box, stop.box) >= .45 for stop in stops):
            continue
        if item.code != "P.111" and any(box_iou(item.box, known.box) >= .45 for known in verified):
            continue
        result = verify_face(image, item.box, item.code)
        if result is None:
            continue
        code, evidence_score = result
        score = item.score if evidence_score is None else evidence_score
        minimum = max(threshold, .65) if code in {"P.111", "R.415a"} else threshold
        if score >= minimum:
            verified.append(Detection(code=code, name=labels[code], score=score, box=item.box))

    verified = suppress_overlaps(verified, .45)
    for box, family in color_sign_boxes(image):
        if any(box_iou(box, known.box) >= .45 for known in [*stops, *verified]):
            continue
        result = verify_face(image, box, family)
        if result is None:
            continue
        code, score = result
        if score is not None and score >= threshold:
            verified.append(Detection(code=code, name=labels[code], score=score, box=box))

    lane_boards = [item.box for item in verified if item.code.startswith("R.412")]
    remaining = []
    for item in detections:
        if any(box_iou(item.box, match.box) >= .45 for match in verified):
            continue
        if item.code in TURN_CODES and not has_visible_turn_mark(image, item.box):
            continue
        if item.code == "I.407a":
            x, y, right, bottom = item.box
            if any(left <= x and top <= y and right <= edge and bottom <= base
                   for left, top, edge, base in lane_boards):
                continue
        remaining.append(item)
    return [*remaining, *verified]


def detect_new_image_classes(image: Image.Image, threshold: float, image_model) -> list[Detection]:
    from ai.inference import RefinedDetector, get_detector
    from ai.image_signs import has_incompatible_face

    try:
        with model_lock:
            model = get_detector(settings.model_path)
        known = {normalize_code(code) for code in image_model.codes}
        detections = []
        for item in model.detect(image, max(threshold, .40)):
            code = normalize_code(item.code)
            if code in known:
                if not isinstance(model, RefinedDetector):
                    continue
                from ai.refiner import evidence
                vote = evidence(image, code, item.score, item.box)
                if not vote or vote[0] != code or vote[1] < .8:
                    continue
            elif item.score < .65:
                continue
            if not has_incompatible_face(image, code, item.box):
                detections.append(Detection(code=code, name=item.name, score=item.score, box=item.box))
        return detections
    except Exception:
        logger.exception("Expanded image classes inference failed")
        return []


def detect_with_model(image: Image.Image, threshold: float, *,
                      still_image: bool = False) -> list[Detection]:
    if still_image:
        from ai.sign_charts import detect_chart
        from ai.photo_signs import PHOTO_SIGN_NAMES, match_illustration
        from ai.image_signs import STOP_CODE, STOP_NAME
        from ai.inference import traffic_sign_labels

        illustration = match_illustration(image)
        if illustration is not None:
            code, score = illustration
            names = {**traffic_sign_labels(), **PHOTO_SIGN_NAMES, STOP_CODE: STOP_NAME}
            if code in names:
                if score < threshold:
                    return []
                return [Detection(code=code, name=names[code], score=score, box=(0, 0, *image.size))]

        try:
            chart = detect_chart(image)
        except Exception:
            logger.exception("Prohibition-sign chart recognition failed")
            chart = None
        if chart is not None:
            categories = {"P": "Biển cấm", "DP": "Biển hết hạn chế", "R": "Biển hiệu lệnh"}
            results = [Detection(code=item.code, name=item.name, score=item.score, box=item.box,
                                 category=categories[item.code.split(".")[0]])
                       for item in chart if item.score >= threshold]
            return sorted(results, key=lambda item: item.score, reverse=True)

    model_path = (settings.image_model_path or settings.model_path) if still_image else settings.model_path
    try:
        # Keep the model dependencies optional when the backend runs in mock mode.
        from ai.inference import get_detector
        from app import YoloDetector

        with model_lock:
            model = get_detector(model_path)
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
    if still_image:
        from ai.image_signs import has_incompatible_face
        from app import box_iou

        if model_path is not None:
            # Keep the primary model's boxes when VTSR returns overlapping candidates.
            fallback_threshold = max(threshold, .50) if detections else threshold
            supplemental = detect_with_vtsr(image, fallback_threshold, try_closeup=not detections)
            merge_detections(detections, supplemental)

        stop_signs = detect_stop_signs(image, threshold)
        detections = [item for item in detections
                      if all(box_iou(item.box, stop.box) < .45 for stop in stop_signs)
                      and not has_incompatible_face(image, item.code, item.box)]
        detections.extend(stop_signs)
        expanded = detect_expansion_signs(image, threshold)
        merge_detections(detections, [item for item in expanded
                                     if not has_incompatible_face(image, item.code, item.box)], replace_weak=True)
        detections = verify_photo_results(image, detections, threshold)
        if settings.model_path is not None and model_path != settings.model_path:
            merge_detections(detections, detect_new_image_classes(image, threshold, model))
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


def detect_image(image: Image.Image, threshold: float) -> tuple[list[Detection], list[DetectionBox]]:
    """Return verified results and unresolved regions separately."""
    if settings.detection_mode == "model":
        from ai.mixed_sign_charts import detect_mixed_chart
        from ..database import CATEGORIES

        try:
            chart = detect_mixed_chart(image, threshold)
        except Exception:
            logger.exception("Mixed traffic-sign chart recognition failed")
            chart = None
        if chart is not None:
            results = [Detection(code=item.code, name=item.name, score=item.score, box=item.box,
                                 category=CATEGORIES[item.code.split(".")[0]][1])
                       for item in chart.detections]
            return results, chart.unclassified
    return detect_pixels(image, threshold, still_image=True), []


def detect_camera_pixels(image: Image.Image, threshold: float) -> list[Detection]:
    detections = detect_pixels(image, threshold)
    if settings.detection_mode == "model":
        from ai.camera_signs import keep_right_detections

        detections.extend(
            Detection(code=item.code, name=item.name, score=item.score, box=item.box)
            for item in keep_right_detections(image, threshold, [item.box for item in detections])
        )
    return sorted(detections, key=lambda item: item.score, reverse=True)
