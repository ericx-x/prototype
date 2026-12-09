import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.core.dependencies import ensure_self_or_admin, get_current_user, require_admin
from src.db.session import get_db
from src.modules.models.users_models import UserTable
from src.modules.schemas.users_schemas import (
    UserCreate,
    UserList,
    UserResponse,
    UserUpdate,
)
from src.services import users_service

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _: UserTable = Depends(require_admin),
) -> UserResponse:
    return users_service.create_user(db, payload)


@router.get("", response_model=UserList)
def list_users(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: UserTable = Depends(require_admin),
) -> UserList:
    items, total = users_service.list_users(db, limit=limit, offset=offset)
    return UserList(items=items, total=total)


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_user),
) -> UserResponse:
    ensure_self_or_admin(current_user, user_id)
    return users_service.get_user(db, user_id)


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_user),
) -> UserResponse:
    is_admin = ensure_self_or_admin(current_user, user_id)

    # Non-admins may edit their own profile but not privilege-bearing fields.
    privileged_fields = payload.model_fields_set & {"role", "is_active"}
    if privileged_fields and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can change role or activation",
        )

    # Avoid locking the last admin out through a self-deactivation/demotion.
    if privileged_fields and current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot change your own role or activation",
        )

    return users_service.update_user(db, user_id, payload)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(require_admin),
) -> None:
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account",
        )
    users_service.delete_user(db, user_id)
