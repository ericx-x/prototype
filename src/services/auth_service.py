from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.security import DUMMY_PASSWORD_HASH, verify_password
from src.modules.models.users_models import UserTable

_INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid email or password",
    headers={"WWW-Authenticate": "Bearer"},
)


def authenticate(db: Session, email: str, password: str) -> UserTable:
    """Return the user when the credentials match an active account."""
    user = db.scalar(select(UserTable).where(UserTable.email == email.strip().lower()))

    # Always verify against a hash: unknown emails pay the same argon2 cost and
    # get the same error, so the endpoint does not leak account existence.
    password_hash = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
    password_ok = verify_password(password, password_hash)

    if user is None or not password_ok or not user.is_active:
        raise _INVALID_CREDENTIALS

    return user
