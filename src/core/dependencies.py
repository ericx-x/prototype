import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from src.core.security import decode_access_token
from src.db.session import get_db
from src.models.users_models import Roles, UserTable

# auto_error=False lets us return a uniform 401 shape ourselves.
_bearer = HTTPBearer(auto_error=False)

_CREDENTIALS_ERROR = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def resolve_user_from_claims(db: Session, claims: dict) -> UserTable:
    """Load an active user and verify the token version from JWT claims."""
    try:
        user_id = uuid.UUID(claims.get("sub"))
    except TypeError, ValueError:
        raise _CREDENTIALS_ERROR from None

    user = db.get(UserTable, user_id)
    if user is None or not user.is_active:
        raise _CREDENTIALS_ERROR

    # Password changes bump token_version, invalidating tokens issued before.
    token_version = claims.get("ver", 0)
    if not isinstance(token_version, int) or token_version != user.token_version:
        raise _CREDENTIALS_ERROR

    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> UserTable:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    claims = decode_access_token(credentials.credentials)
    return resolve_user_from_claims(db, claims)


def require_admin(current_user: UserTable = Depends(get_current_user)) -> UserTable:
    if current_user.role is not Roles.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required",
        )
    return current_user


def ensure_self_or_admin(current_user: UserTable, user_id: uuid.UUID) -> bool:
    """Return True when the caller is an admin, False when acting on self."""
    if current_user.role is Roles.ADMIN:
        return True
    if current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only access your own account",
        )
    return False
