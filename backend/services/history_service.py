"""Persist ownership and keep a historical snapshot of each result."""

from collections import Counter
from sqlalchemy import select
from ..models import DetectionDetail, DetectionSession, TrafficSign


def enrich_results(db, results):
    keys = {item.code for item in results}
    rows = {row.yolo_name: row for row in db.scalars(select(TrafficSign).where(TrafficSign.yolo_name.in_(keys)))}
    for item in results:
        row = rows.get(item.code)
        if row:
            item.sign_id = row.id
            item.class_id = row.class_id
            item.category = row.category.name
            item.meaning = row.meaning
    return results


def save_session(db, user_id, source, filename, mode, results):
    if user_id is None:
        return None
    session = DetectionSession(user_id=user_id, source=source, filename=filename[:255], mode=mode)
    session.details = [DetectionDetail(sign_id=item.sign_id, code=item.code, name=item.name,
                                       score=item.score, box=list(item.box)) for item in results]
    db.add(session)
    db.commit()
    return session.id


def session_data(row, detail=False):
    data = {"id": row.id, "source": row.source, "filename": row.filename, "mode": row.mode,
            "created_at": row.created_at.isoformat() + "Z", "count": len(row.details)}
    if detail:
        data["detections"] = [{"code": item.code, "name": item.name, "score": item.score, "box": item.box}
                              for item in row.details]
    return data


def summarize(db, user_id=None):
    query = select(DetectionSession).where(DetectionSession.mode == "model")
    if user_id is not None:
        query = query.where(DetectionSession.user_id == user_id)
    sessions = db.scalars(query.order_by(DetectionSession.created_at, DetectionSession.id)).all()
    dates = Counter(str(row.created_at.date()) for row in sessions)
    sources = Counter(row.source for row in sessions)
    names = {}
    signs = Counter()
    for row in sessions:
        for item in row.details:
            names[item.code] = item.name
            signs[item.code] += 1
    top = signs.most_common(10)
    catalog_names = dict(db.execute(select(TrafficSign.yolo_name, TrafficSign.name)
                                    .where(TrafficSign.yolo_name.in_([code for code, _ in top]))).all())
    return {"sessions": len(sessions), "signs": signs.total(), "sources": dict(sources),
            "series": [{"date": date, "count": dates[date]} for date in sorted(dates)],
            "top": [{"code": code, "name": catalog_names.get(code, names[code]), "count": count} for code, count in top]}


class SessionSigns:
    """Keep one strongest observation per class during a video or camera session."""

    def __init__(self):
        self.by_code = {}

    def add(self, detections):
        for item in detections:
            previous = self.by_code.get(item.code)
            if previous is None or item.score > previous.score:
                self.by_code[item.code] = item

    def results(self):
        return list(self.by_code.values())
