from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.core.config import settings
from src.core.dependencies import get_current_user
from src.core.security import create_access_token
from src.db.session import get_db
from src.modules.schemas.auth_schemas import LoginRequest, Token
from src.modules.schemas.users_schemas import UserResponse
from src.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Token)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> Token:
    user = auth_service.authenticate(db, payload.email, payload.password)
    return Token(
        access_token=create_access_token(user.id, user.role.value),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get("/me", response_model=UserResponse)
def me(current_user=Depends(get_current_user)) -> UserResponse:
    return current_user
