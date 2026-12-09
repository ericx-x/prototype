import datetime as dt
import uuid

import jwt
from fastapi import HTTPException, status
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from src.core.config import settings

# Argon2id with pwdlib's recommended parameters.
_password_hash = PasswordHash.recommended()

# Verified against when an email does not exist, so login timing does not
# reveal whether an account is registered.
DUMMY_PASSWORD_HASH = _password_hash.hash("not-a-real-password")

_CREDENTIALS_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password, password_hash)
    except UnknownHashError:
        # Corrupted/legacy hash: treat as a failed login instead of a 500.
        return False


def create_access_token(subject: uuid.UUID, role: str, token_version: int) -> str:
    """Issue a signed JWT carrying the user id, role and token version."""
    now = dt.datetime.now(dt.UTC)
    payload = {
        "sub": str(subject),
        "role": role,
        "ver": token_version,
        "iat": now,
        "exp": now + dt.timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(
            token, settings.secret_key, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError as exc:
        raise _CREDENTIALS_ERROR from exc
