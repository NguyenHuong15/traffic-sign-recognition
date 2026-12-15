from fastapi import APIRouter, Query
from sqlalchemy import or_, select
from ..core.dependencies import Db, failure
from ..models import Category, TrafficSign

router = APIRouter(prefix="/api", tags=["Danh mục"])


def category_data(row):
    return {"id": row.id, "slug": row.slug, "name": row.name}


def sign_data(row):
    return {"id": row.id, "code": row.code, "yolo_name": row.yolo_name, "name": row.name,
            "meaning": row.meaning, "class_id": row.class_id, "active": row.active, "category": category_data(row.category)}


def sign_query(q, category):
    query = select(TrafficSign).order_by(TrafficSign.code, TrafficSign.yolo_name)
    if q:
        query = query.where(or_(TrafficSign.name.icontains(q, autoescape=True),
                               TrafficSign.code.icontains(q, autoescape=True)))
    if category:
        query = query.join(TrafficSign.category).where(Category.slug == category)
    return query


@router.get("/signs")
def signs(db: Db, q: str = Query("", max_length=100), category: str = Query("", max_length=40)):
    return [sign_data(row) for row in db.scalars(sign_query(q, category).where(TrafficSign.active.is_(True)))]


@router.get("/signs/{sign_id}")
def sign_detail(sign_id: int, db: Db):
    row = db.get(TrafficSign, sign_id)
    if row is None or not row.active:
        raise failure(404, "sign_not_found", "Không tìm thấy biển báo.")
    return sign_data(row)


@router.get("/categories")
def categories(db: Db):
    return [category_data(row) for row in db.scalars(select(Category).order_by(Category.id))]
