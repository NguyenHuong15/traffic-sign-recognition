"""Public response models for traffic-sign detection."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, computed_field


ImageFormat = Literal["JPEG", "PNG", "WEBP"]
Coordinate = Annotated[int, Field(ge=0)]
DetectionBox = tuple[Coordinate, Coordinate, Coordinate, Coordinate]


class ImageMetadata(BaseModel):
    filename: str
    format: ImageFormat
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    size_bytes: int = Field(gt=0)


class Detection(BaseModel):
    code: str = Field(examples=["P.102"])
    name: str = Field(examples=["Cấm đi ngược chiều"])
    score: float = Field(ge=0, le=1, examples=[0.95])
    box: DetectionBox = Field(
        description="[trái, trên, phải, dưới] theo pixel trên ảnh gốc sau khi áp dụng hướng EXIF.",
        examples=[[160, 120, 480, 360]],
    )
    class_id: int | None = None
    sign_id: int | None = None
    category: str | None = None
    meaning: str | None = None

    @computed_field
    @property
    def confidence(self) -> float:
        return self.score

    @computed_field
    @property
    def bbox(self) -> tuple[int, int, int, int]:
        return self.box


class DetectionResponse(BaseModel):
    mode: Literal["mock", "model"]
    image: ImageMetadata
    detections: list[Detection]
    unclassified: list[DetectionBox] = Field(default_factory=list)
    history_id: int | None = None
    annotated_image: str | None = None


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
