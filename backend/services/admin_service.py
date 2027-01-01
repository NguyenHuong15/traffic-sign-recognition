"""Initialize the first administrator from explicitly provided credentials."""

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import func, select
from ..core.config import settings
from ..core.security import passwords
from ..database import SessionLocal
from ..models import User


def bootstrap_admin():
    if not settings.admin_email and not settings.admin_password:
        return
    email = TypeAdapter(EmailStr).validate_python(settings.admin_email).casefold()
    if len(settings.admin_password) < 8 or len(settings.admin_password) > 128:
        raise ValueError("BACKEND_ADMIN_PASSWORD phải dài 8–128 ký tự.")
    with SessionLocal.begin() as db:
        if db.scalar(select(func.count(User.id)).where(User.role == "admin")):
            return
        if db.scalar(select(User).where(User.email == email)):
            raise ValueError("Email khởi tạo Admin đã thuộc tài khoản khác.")
        db.add(User(email=email, name="Quản trị viên", role="admin", password_hash=passwords.hash(settings.admin_password)))


def bootstrap_default_user():
    if not settings.user_email and not settings.user_password:
        return
    email = TypeAdapter(EmailStr).validate_python(settings.user_email).casefold()
    if len(settings.user_password) < 8 or len(settings.user_password) > 128:
        raise ValueError("BACKEND_USER_PASSWORD phải dài 8–128 ký tự.")
    with SessionLocal.begin() as db:
        if db.scalar(select(User).where(User.email == email)):
            return
        db.add(User(email=email, name=settings.user_name or "Người dùng", role="user",
                    password_hash=passwords.hash(settings.user_password)))
