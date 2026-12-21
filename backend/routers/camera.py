"""Streaming frames over an authenticated, one-request-at-a-time WebSocket."""

import asyncio
from io import BytesIO
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, UploadFile

from ..core.config import settings
from ..core.dependencies import authenticated_user
from ..database import SessionLocal
from ..services.detection_service import detect_camera_pixels
from ..services.file_service import validate_image
from ..services.history_service import SessionSigns, enrich_results, save_session

router = APIRouter(tags=["Camera"])


def user_id(token):
    with SessionLocal() as db:
        return authenticated_user(db, token).id


def detect_frame(payload, threshold):
    file = UploadFile(BytesIO(payload), size=len(payload), filename="frame.jpg", headers=Headers({"Content-Type": "image/jpeg"}))
    meta, pixels = validate_image(file, settings, keep_pixels=True)
    with pixels, SessionLocal() as db:
        detections = enrich_results(db, detect_camera_pixels(pixels, threshold))
    return meta.width, meta.height, detections


def store(user, results):
    with SessionLocal() as db:
        return save_session(db, user, "camera", "Camera", settings.detection_mode, results)


@router.websocket("/api/detect/camera")
async def camera(socket: WebSocket):
    origin = socket.headers.get("origin")
    if origin and origin not in settings.cors_origins and urlsplit(origin).netloc != socket.headers.get("host"):
        await socket.close(code=1008)
        return
    await socket.accept()
    collector = SessionSigns()
    owner, frames, saved = None, 0, False
    try:
        hello = await asyncio.wait_for(socket.receive_json(), timeout=8)
        token = hello.get("token", "")
        owner = await run_in_threadpool(user_id, token)
        threshold = float(hello.get("threshold", .25))
        if not 0 < threshold <= 1:
            raise ValueError("invalid threshold")
        await socket.send_json({"type": "ready", "mode": settings.detection_mode})
        while True:
            event = await asyncio.wait_for(socket.receive(), timeout=90)
            if event["type"] == "websocket.disconnect":
                break
            if event.get("text") == "stop":
                history_id = await run_in_threadpool(store, owner, collector.results()) if frames else None
                saved = True
                await socket.send_json({"type": "done", "history_id": history_id})
                await socket.close()
                break
            payload = event.get("bytes")
            if not payload or len(payload) > 512 * 1024:
                await socket.send_json({"type": "error", "message": "Khung JPEG cần nhỏ hơn 512 KiB."})
                continue
            if frames % 30 == 0:
                await run_in_threadpool(user_id, token)
            try:
                width, height, detections = await run_in_threadpool(detect_frame, payload, threshold)
            except HTTPException as error:
                await socket.send_json({"type": "error", **error.detail})
                continue
            collector.add(detections)
            frames += 1
            await socket.send_json({"type": "result", "width": width, "height": height,
                                    "detections": [item.model_dump(mode="json") for item in detections]})
    except WebSocketDisconnect:
        pass
    except (HTTPException, ValueError, TypeError, AttributeError, TimeoutError):
        await socket.close(code=1008)
    finally:
        if owner is not None and frames and not saved:
            await run_in_threadpool(store, owner, collector.results())
