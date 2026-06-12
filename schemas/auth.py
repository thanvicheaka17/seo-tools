from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from schemas.subscription import SubscriptionResponse


class LoginRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    email: EmailStr
    password: str = Field(min_length=1)


class RegisterRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    email: EmailStr
    password: str = Field(min_length=8)
    confirm_password: str = Field(min_length=8, alias="confirmPassword")
    full_name: str | None = Field(default=None, alias="fullName")

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class UserResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    email: EmailStr
    full_name: str | None = Field(default=None, serialization_alias="fullName")
    auth_provider: str = Field(serialization_alias="authProvider")
    role: str
    created_at: datetime | None = Field(serialization_alias="createdAt")


class LoginResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    expires_in: int = Field(serialization_alias="expiresIn")
    expires_at: datetime = Field(serialization_alias="expiresAt")
    user: UserResponse


class MeResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user: UserResponse | None = None
    subscription: SubscriptionResponse | None = None


class GoogleOAuthStatus(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    enabled: bool
