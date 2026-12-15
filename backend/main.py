from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core.config import settings
from .database import init_database
from .routers import admin, auth, health, history, signs
from .services.admin_service import bootstrap_admin


@asynccontextmanager
async def lifespan(_app):
    init_database()
    bootstrap_admin()
    yield


app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Content-Type", "Authorization"])


@app.exception_handler(HTTPException)
async def request_error(_request, error):
    detail = error.detail if isinstance(error.detail, dict) else {"code": "http_error", "message": error.detail}
    return JSONResponse(status_code=error.status_code, content={"error": detail}, headers=error.headers)


for module in (health, auth, signs, history, admin):
    app.include_router(module.router)
