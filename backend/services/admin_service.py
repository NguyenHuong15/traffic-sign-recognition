"""Initialize the first administrator and optional default demo user."""

import os
from pydantic import EmailStr, TypeAdapter
from sqlalchemy import func, select
from ..core.config import settings
from ..core.security import passwords
from ..database import SessionLocal
from ..models import User


def _demo_default(value: str, fallback: str) -> str:
    on_cloud = bool(os.getenv("RENDER") or os.getenv("RENDER_SERVICE_ID") or os.getenv("RENDER_EXTERNAL_URL"))
    return value or (fallback if (on_cloud or settings.detection_mode == "model") else "")


def bootstrap_admin():
    admin_email = _demo_default(settings.admin_email, "admin@traffic-ai.example.com")
    admin_password = _demo_default(settings.admin_password, "admin123")
    if not admin_email and not admin_password:
        return
    email = TypeAdapter(EmailStr).validate_python(admin_email).casefold()
    if len(admin_password) < 8 or len(admin_password) > 128:
        raise ValueError("BACKEND_ADMIN_PASSWORD phải dài 8–128 ký tự.")
    with SessionLocal.begin() as db:
        if db.scalar(select(func.count(User.id)).where(User.role == "admin")):
            return
        if db.scalar(select(User).where(User.email == email)):
            raise ValueError("Email khởi tạo Admin đã thuộc tài khoản khác.")
        db.add(User(email=email, name="Quản trị viên", role="admin", password_hash=passwords.hash(admin_password)))


def bootstrap_default_user():
    user_email = _demo_default(settings.user_email, "izgmh156@gmail.com")
    user_password = _demo_default(settings.user_password, "mhun1506")
    user_name = settings.user_name or "Mỹ Hương"
    if not user_email and not user_password:
        return
    email = TypeAdapter(EmailStr).validate_python(user_email).casefold()
    if len(user_password) < 8 or len(user_password) > 128:
        raise ValueError("BACKEND_USER_PASSWORD phải dài 8–128 ký tự.")
    with SessionLocal.begin() as db:
        if db.scalar(select(User).where(User.email == email)):
            return
        db.add(User(email=email, name=user_name, role="user",
                    password_hash=passwords.hash(user_password)))
