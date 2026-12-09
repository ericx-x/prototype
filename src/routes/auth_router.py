from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.core.config import settings
from src.core.dependencies import (
    get_current_user,
    resolve_user_from_claims,
)
from src.core.rate_limit import login_rate_limit, password_rate_limit
from src.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
)
from src.db.session import get_db
from src.models.users_models import UserTable
from src.schemas.auth_schemas import (
    ChangePassword,
    LoginRequest,
    RefreshRequest,
    Token,
)
from src.schemas.users_schemas import UserResponse
from src.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_for(user: UserTable) -> Token:
    return Token(
        access_token=create_access_token(user.id, user.role.value, user.token_version),
        refresh_token=create_refresh_token(
            user.id, user.role.value, user.token_version
        ),
        expires_in=settings.access_token_expire_minutes * 60,
        refresh_expires_in=settings.refresh_token_expire_days * 86_400,
    )


@router.post("/login", response_model=Token, dependencies=[Depends(login_rate_limit)])
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> Token:
    user = auth_service.authenticate(db, payload.email, payload.password)
    return _token_for(user)


@router.post("/refresh", response_model=Token, dependencies=[Depends(login_rate_limit)])
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> Token:
    claims = decode_refresh_token(payload.refresh_token)
    user = resolve_user_from_claims(db, claims)
    return _token_for(user)


@router.get("/me", response_model=UserResponse)
def me(current_user: UserTable = Depends(get_current_user)) -> UserResponse:
    return current_user


@router.patch(
    "/password",
    response_model=Token,
    dependencies=[Depends(password_rate_limit)],
)
def change_password(
    payload: ChangePassword,
    db: Session = Depends(get_db),
    current_user: UserTable = Depends(get_current_user),
) -> Token:
    user = auth_service.change_password(
        db, current_user, payload.current_password, payload.new_password
    )
    # Old tokens are now invalid; hand back a fresh pair for this session.
    return _token_for(user)
