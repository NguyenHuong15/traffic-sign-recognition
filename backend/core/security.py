"""Password hashes and revocable JWTs."""

from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
import jwt
from pwdlib import PasswordHash
from .config import settings

passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(token_urlsafe(24))


def create_access_token(user):
    return jwt.encode({"sub": str(user.id), "ver": user.token_version,
                       "exp": datetime.now(UTC) + timedelta(minutes=settings.token_minutes)},
                      settings.jwt_secret, algorithm="HS256")


def read_access_token(token):
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub", "ver"]})
    return int(claims["sub"]), int(claims["ver"])
