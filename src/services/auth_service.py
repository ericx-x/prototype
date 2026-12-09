from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.security import verify_password
from src.modules.models.users_models import UserTable


def authenticate(db: Session, email: str, password: str) -> UserTable:
    """Return the user when the credentials match an active account."""
    user = db.scalar(select(UserTable).where(UserTable.email == email.strip().lower()))

    # Always run a hash comparison shape-wise: reject unknown users early here,
    # but keep the public error identical to avoid account enumeration.
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    return user
