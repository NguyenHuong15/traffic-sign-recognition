"""FastAPI application, upload limits, CORS and route registration."""

from contextlib import asynccontextmanager
from http import HTTPStatus
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .core.config import settings
from .database import init_database
from .routers import admin, auth, camera, detection, health, history, signs, video
from .services.admin_service import bootstrap_admin, bootstrap_default_user
from .schemas.detection import ErrorDetail, ErrorResponse
from .services.file_service import upload_size_error


def error_response(status: int, detail: dict, headers: dict | None = None) -> JSONResponse:
    payload = ErrorResponse(error=ErrorDetail(**detail))
    return JSONResponse(status_code=status, content=payload.model_dump(), headers=headers)


class UploadLimitResponse:
    """Give the framework's early size rejection the same JSON as route errors."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        replacement = None

        async def send_response(message: Message) -> None:
            nonlocal replacement
            if message["type"] == "http.response.start" and message["status"] == 413:
                headers = Headers(raw=message.get("headers", []))
                if not headers.get("content-type", "").startswith("application/json"):
                    replacement = error_response(413, upload_size_error().detail)
                    preserved = [(name, value) for name, value in headers.raw
                                 if name not in (b"content-type", b"content-length")]
                    message = {**message, "headers": preserved + replacement.raw_headers}
            elif message["type"] == "http.response.body" and replacement is not None:
                if message.get("more_body", False):
                    return
                message = {**message, "body": replacement.body}
            await send(message)

        await self.app(scope, receive, send_response)


@asynccontextmanager
async def lifespan(app):
    init_database()
    bootstrap_admin()
    bootstrap_default_user()
    yield


app = FastAPI(title=settings.app_name, version=settings.app_version, docs_url="/docs", lifespan=lifespan)
app.add_middleware(UploadLimitResponse)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Content-Type", "Authorization"])


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, error: HTTPException) -> JSONResponse:
    if isinstance(error.detail, dict):
        return error_response(error.status_code, error.detail, error.headers)
    if error.status_code == 413:
        return error_response(413, upload_size_error().detail)
    if error.status_code == 400:
        return error_response(400, {"code": "invalid_multipart", "message": "Yêu cầu multipart không hợp lệ."})
    return error_response(error.status_code, {"code": "http_error", "message": HTTPStatus(error.status_code).phrase},
                          error.headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    if any(item["type"] == "missing" and item["loc"] == ("body", "file") for item in error.errors()):
        return error_response(422, {"code": "missing_file", "message": "Thiếu trường file chứa ảnh."})
    if any(item["loc"] == ("query", "threshold") for item in error.errors()):
        return error_response(422, {"code": "invalid_threshold", "message": "Ngưỡng phải lớn hơn 0 và không quá 1."})
    return error_response(422, {"code": "invalid_request", "message": "Dữ liệu nhập thiếu hoặc sai định dạng."})


for module in (health, detection, auth, signs, history, video, camera, admin):
    app.include_router(module.router)


FRONTEND_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if (FRONTEND_DIST / "index.html").is_file():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith(("api/", "api", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(FRONTEND_DIST.resolve()):
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
