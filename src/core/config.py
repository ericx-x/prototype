import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int
    refresh_token_expire_days: int
    login_rate_limit: int
    login_rate_window_seconds: int


# Central place for security-related configuration. A weak default is used so
# the container still boots in dev; production must override SECRET_KEY.
settings = Settings(
    secret_key=os.getenv("SECRET_KEY", "dev-insecure-change-me"),
    jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
    access_token_expire_minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15")),
    refresh_token_expire_days=int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")),
    login_rate_limit=int(os.getenv("LOGIN_RATE_LIMIT", "10")),
    login_rate_window_seconds=int(os.getenv("LOGIN_RATE_WINDOW_SECONDS", "60")),
)
