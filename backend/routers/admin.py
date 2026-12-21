"""Admin account status, catalog and aggregate statistics."""

from typing import Annotated
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from ..core.dependencies import AdminUser, Db, failure, require_admin
from ..models import Category, TrafficSign, User
from ..services.history_service import summarize
from .auth import public_user
from .signs import category_data, sign_data, sign_query

router = APIRouter(prefix="/api/admin", tags=["Quản trị"], dependencies=[Depends(require_admin)])
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class StatusForm(BaseModel):
    active: bool


class CategoryForm(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    slug: Annotated[str, StringConstraints(pattern="^[a-z0-9-]{1,40}$")]


class SignForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Text
    meaning: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    category_id: int


class NewSignForm(SignForm):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
    yolo_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48)]


def lookup(db, model, key):
    item = db.get(model, key)
    if item is None:
        raise failure(404, "not_found", "Không tìm thấy dữ liệu.")
    return item


def commit(db):
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise failure(409, "data_conflict", "Mã bị trùng hoặc dữ liệu đang được sử dụng.") from error


@router.get("/users")
def users(db: Db, q: str = Query("", max_length=100)):
    query = select(User).where(or_(User.email.icontains(q, autoescape=True), User.name.icontains(q, autoescape=True)))
    return [public_user(row) for row in db.scalars(query.order_by(User.id.desc()).limit(200))]


@router.patch("/users/{key}/status")
def update_user(key: int, form: StatusForm, db: Db, admin: AdminUser):
    user = lookup(db, User, key)
    if admin.id == key and not form.active:
        raise failure(409, "self_lock", "Không thể khóa chính tài khoản đang quản trị.")
    if user.active != form.active:
        user.token_version += 1
        user.active = form.active
    commit(db)
    return public_user(user)


@router.get("/signs")
def signs(db: Db, q: str = Query("", max_length=100)):
    return [sign_data(row) for row in db.scalars(sign_query(q, ""))]


@router.post("/signs", status_code=201)
def add_sign(form: NewSignForm, db: Db):
    category = lookup(db, Category, form.category_id)
    sign = TrafficSign(**form.model_dump(exclude={"category_id"}), category=category)
    db.add(sign)
    commit(db)
    return sign_data(sign)


@router.put("/signs/{key}")
def update_sign(key: int, form: SignForm, db: Db):
    sign = lookup(db, TrafficSign, key)
    sign.category = lookup(db, Category, form.category_id)
    sign.name, sign.meaning = form.name, form.meaning
    commit(db)
    return sign_data(sign)


@router.patch("/signs/{key}/status")
def show_sign(key: int, form: StatusForm, db: Db):
    sign = lookup(db, TrafficSign, key)
    sign.active = form.active
    commit(db)
    return sign_data(sign)


@router.get("/categories")
def categories(db: Db):
    return [category_data(row) for row in db.scalars(select(Category).order_by(Category.id))]


@router.post("/categories", status_code=201)
def add_category(form: CategoryForm, db: Db):
    row = Category(**form.model_dump())
    db.add(row)
    commit(db)
    return category_data(row)


@router.put("/categories/{key}")
def edit_category(key: int, form: CategoryForm, db: Db):
    row = lookup(db, Category, key)
    if row.slug in {"cam", "canh-bao", "hieu-lenh", "chi-dan", "bien-phu", "het-han-che"} and row.slug != form.slug:
        raise failure(409, "catalog_category", "Giữ mã của danh mục chuẩn để đồng bộ danh sách lớp.")
    row.name, row.slug = form.name, form.slug
    commit(db)
    return category_data(row)


@router.delete("/categories/{key}", status_code=204)
def delete_category(key: int, db: Db):
    row = lookup(db, Category, key)
    if row.slug in {"cam", "canh-bao", "hieu-lenh", "chi-dan", "bien-phu", "het-han-che"}:
        raise failure(409, "catalog_category", "Danh mục chuẩn được sử dụng để đồng bộ danh sách lớp.")
    db.delete(row)
    commit(db)


@router.get("/statistics")
def statistics(db: Db):
    return {**summarize(db), "users": db.scalar(select(func.count(User.id))),
            "catalog": db.scalar(select(func.count(TrafficSign.id)))}
