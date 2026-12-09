from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.security import DUMMY_PASSWORD_HASH, hash_password, verify_password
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


def change_password(
    db: Session, user: UserTable, current_password: str, new_password: str
) -> UserTable:
    """Rotate the password and invalidate every previously issued token."""
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    user.password_hash = hash_password(new_password)
    user.token_version += 1
    db.commit()
    db.refresh(user)
    return user
