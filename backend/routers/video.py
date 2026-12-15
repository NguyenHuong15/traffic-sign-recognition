from typing import Annotated
from fastapi import APIRouter, File, Query, UploadFile
from fastapi.responses import FileResponse
from ..core.config import settings
from ..core.dependencies import CurrentUser, failure
from ..services.video_service import create_job, job_data, owned_job

router = APIRouter(prefix="/api/detect/video", tags=["Video"])


@router.post("", status_code=202, max_body_size=settings.max_video_bytes + 65536,
             form_limits={"max_files": 1, "max_fields": 0})
def upload(user: CurrentUser, file: Annotated[UploadFile, File()], threshold: float = Query(.25, gt=0, le=1)):
    return job_data(create_job(file, user.id, threshold))


@router.get("/{job_id}")
def progress(job_id: str, user: CurrentUser):
    return job_data(owned_job(job_id, user.id))


@router.get("/{job_id}/download")
def download(job_id: str, user: CurrentUser):
    job = owned_job(job_id, user.id)
    if job.status != "done" or not job.output.is_file():
        raise failure(409, "video_not_ready", "Video kết quả chưa sẵn sàng.")
    return FileResponse(job.output, media_type="video/mp4", filename="ket-qua.mp4")
