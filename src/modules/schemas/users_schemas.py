import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from src.modules.models.users_models import Roles


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Roles = Roles.USER


class UserUpdate(BaseModel):
    """Every field is optional; only provided fields are applied."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    role: Roles | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def reject_explicit_nulls(self) -> UserUpdate:
        """Distinguish "omitted" from "explicitly null": nulls are invalid."""
        nulls = sorted(
            field for field in self.model_fields_set if getattr(self, field) is None
        )
        if nulls:
            raise ValueError(f"Fields cannot be null: {', '.join(nulls)}")
        return self


class UserResponse(BaseModel):
    """Public representation; never exposes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: EmailStr
    role: Roles
    is_active: bool
    created_at: dt.datetime
    updated_at: dt.datetime


class UserList(BaseModel):
    items: list[UserResponse]
    total: int
