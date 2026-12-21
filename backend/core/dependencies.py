"""Shared HTTP and WebSocket authorization."""

from typing import Annotated
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User
from .security import read_access_token

Db = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def failure(status, code, message):
    return HTTPException(status, detail={"code": code, "message": message})


def authenticated_user(db, token):
    try:
        user_id, version = read_access_token(token)
    except (jwt.InvalidTokenError, ValueError, TypeError) as error:
        raise failure(401, "invalid_token", "Phiên đăng nhập hết hạn hoặc không hợp lệ.") from error
    user = db.get(User, user_id)
    if user is None or not user.active or user.token_version != version:
        raise failure(401, "invalid_token", "Phiên đăng nhập hết hạn hoặc tài khoản đã bị khóa.")
    return user


def optional_user(request: Request, db: Db,
                  credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials:
        return authenticated_user(db, credentials.credentials)
    if request.headers.get("Authorization"):
        raise failure(401, "invalid_token", "Authorization cần mã Bearer hợp lệ.")
    return None


def require_user(user: Annotated[User | None, Depends(optional_user)]):
    if user is None:
        raise failure(401, "login_required", "Vui lòng đăng nhập.")
    return user


def require_admin(user: Annotated[User, Depends(require_user)]):
    if user.role != "admin":
        raise failure(403, "admin_required", "Chức năng dành cho quản trị viên.")
    return user


OptionalUser = Annotated[User | None, Depends(optional_user)]
CurrentUser = Annotated[User, Depends(require_user)]
AdminUser = Annotated[User, Depends(require_admin)]
