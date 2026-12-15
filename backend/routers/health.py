"""Liveness endpoint for the backend."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from ..core.config import settings


router = APIRouter(tags=["Hệ thống"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    detection_mode: Literal["mock", "model"]


@router.get("/health", response_model=HealthResponse, summary="Kiểm tra trạng thái hệ thống")
@router.get("/api/health", response_model=HealthResponse, summary="Kiểm tra trạng thái hệ thống")
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=settings.app_version, detection_mode=settings.detection_mode)
