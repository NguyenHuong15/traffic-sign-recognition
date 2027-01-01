"""Environment settings for the FastAPI backend."""

from pathlib import Path
from secrets import token_urlsafe
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BACKEND_", env_file=".env", extra="ignore")

    app_name: str = "Traffic AI API"
    app_version: str = "1.0.0"
    detection_mode: Literal["mock", "model"] = "mock"
    model_path: Path | None = None
    image_model_path: Path | None = None
    database_url: str = "sqlite:///var/traffic.db"
    jwt_secret: str = Field(default_factory=lambda: token_urlsafe(48), min_length=32)
    token_minutes: int = Field(default=120, gt=0)
    admin_email: str = ""
    admin_password: str = ""
    user_email: str = ""
    user_password: str = ""
    user_name: str = "Người dùng"
    data_dir: Path = Path("var")
    max_video_bytes: int = Field(default=80 * 1024**2, gt=0)
    max_video_seconds: int = Field(default=120, gt=0)
    video_retention_hours: int = Field(default=24, gt=0)
    max_upload_bytes: int = Field(default=10 * 1024**2, gt=0)
    max_image_pixels: int = Field(default=25_000_000, gt=0)
    cors_origins: list[str] = Field(default_factory=lambda: [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ])


settings = Settings()
