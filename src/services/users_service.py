import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.security import hash_password
from src.modules.models.users_models import UserTable
from src.modules.schemas.users_schemas import UserCreate, UserUpdate


def _normalized_email(email: str) -> str:
    return email.strip().lower()


def _email_in_use(db: Session, email: str, exclude_id: uuid.UUID | None = None) -> bool:
    stmt = select(UserTable.id).where(UserTable.email == email)
    if exclude_id is not None:
        stmt = stmt.where(UserTable.id != exclude_id)
    return db.scalar(stmt) is not None


def create_user(db: Session, payload: UserCreate) -> UserTable:
    email = _normalized_email(payload.email)

    if _email_in_use(db, email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    user = UserTable(
        name=payload.name,
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        # The pre-check races with concurrent inserts; the unique index wins.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        ) from exc
    db.refresh(user)
    return user


def get_user(db: Session, user_id: uuid.UUID) -> UserTable:
    user = db.get(UserTable, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


def list_users(db: Session, limit: int, offset: int) -> tuple[list[UserTable], int]:
    total = db.scalar(select(func.count()).select_from(UserTable)) or 0
    items = db.scalars(
        select(UserTable)
        .order_by(UserTable.created_at, UserTable.id)
        .offset(offset)
        .limit(limit)
    ).all()
    return list(items), total


def update_user(db: Session, user_id: uuid.UUID, payload: UserUpdate) -> UserTable:
    user = get_user(db, user_id)
    changes = payload.model_dump(exclude_unset=True)

    if "email" in changes and changes["email"] is not None:
        email = _normalized_email(changes["email"])
        if _email_in_use(db, email, exclude_id=user.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already registered",
            )
        changes["email"] = email

    if changes.get("password") is not None:
        changes["password_hash"] = hash_password(changes.pop("password"))
        # Invalidate the target user's existing tokens.
        changes["token_version"] = user.token_version + 1
    else:
        changes.pop("password", None)

    for field, value in changes.items():
        if value is not None:
            setattr(user, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        ) from exc
    db.refresh(user)
    return user


def delete_user(db: Session, user_id: uuid.UUID) -> None:
    """Soft delete: keep the row for auditing, disable access via is_active."""
    user = get_user(db, user_id)
    user.is_active = False
    db.commit()
