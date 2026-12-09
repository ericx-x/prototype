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


def _create_token(
    subject: uuid.UUID,
    role: str,
    token_version: int,
    token_type: str,
    lifetime: dt.timedelta,
) -> str:
    now = dt.datetime.now(dt.UTC)
    payload = {
        "sub": str(subject),
        "role": role,
        "ver": token_version,
        "token_type": token_type,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(subject: uuid.UUID, role: str, token_version: int) -> str:
    return _create_token(
        subject,
        role,
        token_version,
        "access",
        dt.timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(subject: uuid.UUID, role: str, token_version: int) -> str:
    return _create_token(
        subject,
        role,
        token_version,
        "refresh",
        dt.timedelta(days=settings.refresh_token_expire_days),
    )


def _decode(token: str, expected_type: str) -> dict:
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError as exc:
        raise _CREDENTIALS_ERROR from exc

    # Reject refresh tokens on access endpoints and vice versa.
    if payload.get("token_type") != expected_type:
        raise _CREDENTIALS_ERROR
    return payload


def decode_access_token(token: str) -> dict:
    return _decode(token, "access")


def decode_refresh_token(token: str) -> dict:
    return _decode(token, "refresh")
