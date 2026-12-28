from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.json_schema import SkipJsonSchema


class ShortLinkCreate(BaseModel):
    model_config = ConfigDict(
        title="LinkShortenerCreate",
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {"original_url": "https://example.com"},
            ]
        },
    )

    original_url: str
    expires_at: SkipJsonSchema[datetime | None] = Field(default=None, alias="expiresAt")
    is_active: SkipJsonSchema[bool] = Field(default=True, alias="isActive")

    @field_validator("expires_at", mode="before")
    @classmethod
    def normalize_expires_at(cls, value):
        if value in ("", None):
            return None
        return value


class ShortLinkUpdate(BaseModel):
    model_config = ConfigDict(title="LinkShortenerUpdate", populate_by_name=True)

    original_url: str | None = None
    is_active: bool | None = Field(default=None, alias="isActive")
    expires_at: datetime | None = Field(default=None, alias="expiresAt")

    @field_validator("expires_at", mode="before")
    @classmethod
    def normalize_expires_at(cls, value):
        if value in ("", None):
            return None
        return value


class ShortLinkMeta(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    created_at: datetime | None = Field(serialization_alias="createdAt")
    updated_at: datetime | None = Field(serialization_alias="updatedAt")
    expires_at: datetime | None = Field(serialization_alias="expiresAt")
    is_active: bool = Field(serialization_alias="isActive")


class ShortenLinkResponse(BaseModel):
    model_config = ConfigDict(title="LinkShortenerShorten", populate_by_name=True)

    id: int
    short_code: str
    short_url: str
    created_at: datetime | None = Field(serialization_alias="createdAt")
    updated_at: datetime | None = Field(serialization_alias="updatedAt")
    expires_at: datetime | None = Field(serialization_alias="expiresAt")
    is_active: bool = Field(serialization_alias="isActive")


class ShortLinkClickResponse(BaseModel):
    model_config = ConfigDict(
        title="LinkShortenerClick", from_attributes=True, populate_by_name=True
    )

    id: int
    country_code: str | None = Field(default=None, serialization_alias="country_code")
    region: str | None = None
    user_agent: str | None = Field(default=None, serialization_alias="user_agent")
    referer: str | None = None
    clicked_at: datetime = Field(serialization_alias="clicked_at")


class ShortLinkResponse(BaseModel):
    model_config = ConfigDict(
        title="LinkShortenerItem", from_attributes=True, populate_by_name=True
    )

    id: int
    original_url: str
    short_code: str
    short_url: str
    clicks: int
    created_at: datetime | None = Field(serialization_alias="createdAt")
    updated_at: datetime | None = Field(serialization_alias="updatedAt")
    expires_at: datetime | None = Field(serialization_alias="expiresAt")
    is_active: bool = Field(serialization_alias="isActive")


class CountryClickCount(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    country_code: str = Field(serialization_alias="country_code")
    count: int


class LinkShortenerStatsResponse(BaseModel):
    model_config = ConfigDict(title="LinkShortenerStats", populate_by_name=True)

    total_links: int = Field(serialization_alias="total_links")
    total_clicks: int = Field(serialization_alias="total_clicks")
    active_links: int = Field(serialization_alias="active_links")
    inactive_links: int = Field(serialization_alias="inactive_links")
    expired_links: int = Field(serialization_alias="expired_links")
    clicks_by_country: list[CountryClickCount] = Field(serialization_alias="clicks_by_country")
