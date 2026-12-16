"""Send a desktop image to FastAPI and map its response to display detections."""

from io import BytesIO
from pathlib import Path
from typing import Literal

import httpx
from PIL import Image
from pydantic import ValidationError

from backend.schemas.detection import DetectionResponse, ErrorResponse
from detector import Detection


MIME_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def detect_via_api(image: Image.Image, threshold: float, api_url: str,
                   source_path: Path | None = None) -> tuple[list[Detection], Literal["mock", "model"]]:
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
