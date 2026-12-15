"""Validate a multipart image upload and return its display metadata."""

from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image

from image_utils import prepare_image

from ..core.config import Settings
from ..schemas.detection import ImageMetadata


IMAGE_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def upload_size_error() -> HTTPException:
    return HTTPException(413, detail={
        "code": "upload_too_large", "message": "Tệp tải lên vượt dung lượng cho phép.",
    })


def validate_image(upload: UploadFile, settings: Settings, *,
                   keep_pixels: bool) -> tuple[ImageMetadata, Image.Image | None]:
    limit = settings.max_upload_bytes
    if upload.size is not None and upload.size > limit:
        raise upload_size_error()
    raw = upload.file.read(limit + 1)
    if len(raw) > limit:
        raise upload_size_error()
    if not raw:
        raise HTTPException(422, detail={"code": "empty_file", "message": "Tệp ảnh rỗng."})

    declared = (upload.content_type or "").split(";", 1)[0].strip().lower()
    if declared == "image/jpg":
        declared = "image/jpeg"
    if declared and declared != "application/octet-stream" and declared not in IMAGE_TYPES.values():
        raise HTTPException(415, detail={
            "code": "unsupported_format", "message": "Định dạng được hỗ trợ gồm JPEG, PNG và WebP.",
        })

    try:
        with Image.open(BytesIO(raw), formats=tuple(IMAGE_TYPES)) as image:
            width, height = image.size
            image_format = image.format
            if width * height > settings.max_image_pixels:
                raise HTTPException(413, detail={
                    "code": "too_many_pixels", "message": "Ảnh vượt số pixel cho phép.",
                })
            if declared not in ("", "application/octet-stream", IMAGE_TYPES[image_format]):
                raise HTTPException(415, detail={
                    "code": "format_mismatch", "message": "Kiểu nội dung tải lên không khớp định dạng ảnh.",
                })
            if getattr(image, "is_animated", False):
                raise HTTPException(415, detail={
                    "code": "animated_image", "message": "Vui lòng tải lên ảnh tĩnh.",
                })
            image.verify()

        with Image.open(BytesIO(raw), formats=(image_format,)) as image:
            image.load()
            if image.getexif().get(274) in (5, 6, 7, 8):
                width, height = height, width
            pixels = prepare_image(image) if keep_pixels else None
    except Image.DecompressionBombError as error:
        raise HTTPException(413, detail={
            "code": "too_many_pixels", "message": "Ảnh vượt số pixel cho phép.",
        }) from error
    except (OSError, ValueError, SyntaxError, EOFError) as error:
        raise HTTPException(422, detail={
            "code": "invalid_image", "message": "Tệp không đọc được dưới dạng ảnh JPEG, PNG hoặc WebP.",
        }) from error

    filename = (upload.filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip() or "image"
    metadata = ImageMetadata(filename=filename, format=image_format, width=width, height=height, size_bytes=len(raw))
    return metadata, pixels
