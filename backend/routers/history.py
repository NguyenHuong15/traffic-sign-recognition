from datetime import date, datetime, time
from typing import Literal
from fastapi import APIRouter, Query
from sqlalchemy import select
from ..core.dependencies import CurrentUser, Db, failure
from ..models import DetectionSession
from ..services.history_service import session_data, summarize

router = APIRouter(prefix="/api", tags=["Lịch sử"])


def find_owned(db, user_id, session_id):
    row = db.scalar(select(DetectionSession).where(DetectionSession.id == session_id,
                                                    DetectionSession.user_id == user_id))
    if row is None:
        raise failure(404, "history_not_found", "Không tìm thấy lượt nhận diện.")
    return row


@router.get("/history")
def history(user: CurrentUser, db: Db, source: Literal["image", "video", "camera"] | None = None,
            start: date | None = None, end: date | None = None, limit: int = Query(50, ge=1, le=200),
            offset: int = Query(0, ge=0)):
    query = select(DetectionSession).where(DetectionSession.user_id == user.id)
    if source:
        query = query.where(DetectionSession.source == source)
    if start:
        query = query.where(DetectionSession.created_at >= datetime.combine(start, time.min))
    if end:
        query = query.where(DetectionSession.created_at <= datetime.combine(end, time.max))
    return [session_data(row) for row in db.scalars(query.order_by(DetectionSession.id.desc()).limit(limit).offset(offset))]


@router.get("/history/{session_id}")
def detail(session_id: int, user: CurrentUser, db: Db):
    return session_data(find_owned(db, user.id, session_id), detail=True)


@router.delete("/history/{session_id}", status_code=204)
def delete(session_id: int, user: CurrentUser, db: Db):
    db.delete(find_owned(db, user.id, session_id))
    db.commit()


@router.get("/statistics")
def statistics(user: CurrentUser, db: Db):
    return summarize(db, user.id)
