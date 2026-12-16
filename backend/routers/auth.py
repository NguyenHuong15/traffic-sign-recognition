"""Accounts and profiles."""

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from ..core.dependencies import CurrentUser, Db, failure
from ..core.security import create_access_token, dummy_hash, passwords
from ..models import User
from ..schemas.user import LoginForm, PasswordForm, ProfileForm, RegisterForm

router = APIRouter(prefix="/api", tags=["Tài khoản"])


def public_user(user):
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "active": user.active}


@router.post("/auth/register", status_code=201)
def register(form: RegisterForm, db: Db):
    user = User(email=form.email.casefold(), name=form.name, password_hash=passwords.hash(form.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise failure(409, "email_exists", "Địa chỉ email đã được đăng ký.") from error
    return public_user(user)


@router.post("/auth/login")
def login(form: LoginForm, db: Db):
    user = db.scalar(select(User).where(User.email == form.email.casefold()))
    valid = passwords.verify(form.password, user.password_hash if user else dummy_hash)
    if not (user and user.active and valid):
        raise failure(401, "bad_credentials", "Thông tin đăng nhập không hợp lệ hoặc tài khoản đã bị khóa.")
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": public_user(user)}


@router.get("/users/me")
def profile(user: CurrentUser):
    return public_user(user)


@router.put("/users/me")
def update_profile(form: ProfileForm, user: CurrentUser, db: Db):
    user.name = form.name
    db.commit()
    return public_user(user)


@router.put("/users/password")
def change_password(form: PasswordForm, user: CurrentUser, db: Db):
    if not passwords.verify(form.current_password, user.password_hash):
        raise failure(400, "wrong_password", "Mật khẩu hiện tại chưa đúng.")
    user.password_hash = passwords.hash(form.new_password)
    user.token_version += 1
    db.commit()
    return {"access_token": create_access_token(user)}
