"""Bounded video jobs and browser-compatible MP4 output."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import logging
import math
from pathlib import Path
import subprocess
from threading import Lock
from time import time
from uuid import uuid4

import cv2
import imageio_ffmpeg
from PIL import Image

from ..core.config import settings
from ..core.dependencies import failure
from ..database import SessionLocal
from .detection_service import detect_pixels
from .history_service import SessionSigns, enrich_results, save_session

logger = logging.getLogger(__name__)
pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video")
guard = Lock()
root = settings.data_dir / "videos"
jobs = {}


@dataclass
class VideoJob:
    id: str
    user_id: int
    filename: str
    source: Path
    output: Path
    threshold: float
    status: str = "queued"
    progress: int = 0
    updated: float = field(default_factory=time)
    error: str | None = None
    history_id: int | None = None
    detections: list = field(default_factory=list)


def cleanup(now=None):
    cutoff = (now or time()) - settings.video_retention_hours * 3600
    for key, job in list(jobs.items()):
        if job.status in {"done", "failed"} and job.updated < cutoff:
            job.output.unlink(missing_ok=True)
            jobs.pop(key)
    if root.is_dir():
        active = {path for job in jobs.values() for path in (job.source, job.output)}
        for path in root.iterdir():
            if path.is_file() and path not in active and path.stat().st_mtime < cutoff:
                path.unlink(missing_ok=True)


def create_job(file, user_id, threshold):
    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    extension = Path(filename).suffix.lower()
    if extension not in {".mp4", ".mov", ".avi", ".webm", ".mkv"}:
        raise failure(415, "unsupported_video", "Chọn video MP4, MOV, AVI, WebM hoặc MKV.")
    if not file.size:
        raise failure(422, "empty_file", "Tệp video rỗng.")
    if file.size > settings.max_video_bytes:
        raise failure(413, "upload_too_large", "Tệp video vượt dung lượng cho phép.")
    with guard:
        cleanup()
        if sum(job.status in {"queued", "running"} for job in jobs.values()) >= 4:
            raise failure(429, "queue_full", "Đang có nhiều video chờ. Vui lòng thử lại sau.")
        key = uuid4().hex
        root.mkdir(parents=True, exist_ok=True)
        job = VideoJob(key, user_id, filename, root / f"{key}{extension}", root / f"{key}-result.mp4", threshold)
        jobs[key] = job
    try:
        with job.source.open("xb") as target:
            while chunk := file.file.read(1024 * 1024):
                target.write(chunk)
        pool.submit(process_job, job)
    except Exception:
        job.source.unlink(missing_ok=True)
        with guard:
            jobs.pop(key, None)
        raise
    return job


def owned_job(job_id, user_id):
    with guard:
        cleanup()
        job = jobs.get(job_id)
        if job is None or job.user_id != user_id:
            raise failure(404, "video_not_found", "Không tìm thấy tác vụ video.")
        return job


def job_data(job):
    with guard:
        return {key: getattr(job, key) for key in (
            "id", "filename", "status", "progress", "error", "history_id", "detections"
        )}


def process_job(job):
    with guard:
        job.status = "running"
    try:
        results = render_video(job)
        with SessionLocal() as db:
            enrich_results(db, results)
            history_id = save_session(db, job.user_id, "video", job.filename, settings.detection_mode, results)
        with guard:
            job.status, job.progress, job.history_id, job.detections = "done", 100, history_id, results
    except (ValueError, OSError, cv2.error) as error:
        logger.warning("Video %s failed: %s", job.id, error)
        job.output.unlink(missing_ok=True)
        with guard:
            job.status, job.error = "failed", "Video không đọc được, không mã hóa được hoặc vượt giới hạn."
    except Exception:
        logger.exception("Video %s failed", job.id)
        job.output.unlink(missing_ok=True)
        with guard:
            job.status, job.error = "failed", "Không thể hoàn tất nhận diện video."
    finally:
        job.source.unlink(missing_ok=True)
        with guard:
            job.updated = time()


def render_video(job):
    capture = cv2.VideoCapture(str(job.source))
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        total = capture.get(cv2.CAP_PROP_FRAME_COUNT)
        width, height = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not (capture.isOpened() and 1 <= fps <= 120 and 0 < width * height <= 8_500_000):
            raise ValueError("Invalid video stream")
        max_frames = math.ceil(fps * settings.max_video_seconds)
        if total > max_frames:
            raise ValueError("Video duration exceeds limit")
        scale = min(1, 1280 / max(width, height))
        width, height = max(2, round(width * scale) // 2 * 2), max(2, round(height * scale) // 2 * 2)
        command = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error",
                   "-f", "rawvideo", "-pixel_format", "bgr24", "-video_size", f"{width}x{height}",
                   "-framerate", str(fps), "-i", "pipe:0", "-i", str(job.source), "-map", "0:v", "-map", "1:a?",
                   "-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(job.output)]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            try:
                results, frames = write_frames(capture, encoder.stdin, job, width, height, fps, total, max_frames)
            finally:
                encoder.stdin.close()
            if encoder.wait(timeout=30) or not frames:
                raise ValueError("Could not encode any video frame")
        return results
    finally:
        capture.release()


def write_frames(capture, pipe, job, width, height, fps, total, max_frames):
    from collections import deque

    collector = SessionSigns()
    frame_count, detections = 0, []
    recent_codes: deque[set[str]] = deque(maxlen=2)
    interval = max(1, round(fps / 5))
    strong_floor = max(job.threshold + 0.25, 0.55)
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if frame_count >= max_frames:
            raise ValueError("Video duration exceeds limit")
        frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
        if frame_count % interval == 0:
            with Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)) as pixels:
                raw_detections = detect_pixels(pixels, job.threshold)
            if settings.detection_mode == "model" and (total == 0 or total >= interval * 2):
                confirmed = [
                    item for item in raw_detections
                    if item.score >= strong_floor or any(item.code in prev for prev in recent_codes)
                ]
                recent_codes.append({item.code for item in raw_detections})
                detections = confirmed
            else:
                detections = raw_detections
            collector.add(detections)
            if total:
                with guard:
                    job.progress = min(99, round(100 * frame_count / total))
        for item in detections:
            left, top, right, bottom = item.box
            cv2.rectangle(frame, (left, top), (right - 1, bottom - 1), (75, 206, 255), 2)
            cv2.putText(frame, f"{item.code} {item.score:.0%}", (left, max(15, top - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (75, 206, 255), 1, cv2.LINE_AA)
        pipe.write(frame.tobytes())
        frame_count += 1
    return collector.results(), frame_count
