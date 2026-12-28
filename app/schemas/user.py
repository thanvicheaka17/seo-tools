from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.config import ROLE_STAFF


class UserCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str | None = Field(default=None, alias="fullName")
    role: str = ROLE_STAFF
    plan_slug: str | None = Field(default=None, alias="planSlug")


class UserUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    full_name: str | None = Field(default=None, alias="fullName")
    role: str | None = None
    is_active: bool | None = Field(default=None, alias="isActive")
    password: str | None = Field(default=None, min_length=8)
    plan_slug: str | None = Field(default=None, alias="planSlug")


class UserDetailResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    email: EmailStr
    full_name: str | None = Field(default=None, serialization_alias="fullName")
    auth_provider: str = Field(serialization_alias="authProvider")
    role: str
    is_active: bool = Field(serialization_alias="isActive")
    created_at: datetime | None = Field(serialization_alias="createdAt")
