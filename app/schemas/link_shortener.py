from datetime import date, datetime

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


class DailyClicks(BaseModel):
    date: date
    total: int
    unique: int


class UtmBreakdown(BaseModel):
    sources: dict[str, int]
    mediums: dict[str, int]
    campaigns: dict[str, int]


class LinkStats(BaseModel):
    total_clicks: int
    unique_clicks: int
    human_clicks: int
    bot_clicks: int
    qr_scans: int
    first_clicked_at: datetime | None
    last_clicked_at: datetime | None
    top_countries: dict[str, int]
    clicks_by_country: dict[str, int]  # every country, for the map
    top_cities: dict[str, int]
    devices: dict[str, int]
    os: dict[str, int]
    browsers: dict[str, int]
    referrers: dict[str, int]
    utm_breakdown: UtmBreakdown
    clicks_by_date: list[DailyClicks]
    clicks_by_hour_utc: dict[str, int]
    timezone: str  # of clicks_by_hour_local
    clicks_by_hour_local: dict[str, int]


class LinkDetailsResponse(BaseModel):
    model_config = ConfigDict(title="LinkShortenerDetails")

    code: str
    short_url: str
    destination_url: str
    created_at: datetime | None
    stats: LinkStats


class LinkClickItem(BaseModel):
    id: int
    clicked_at: datetime | None
    ip_address: str | None
    country_code: str | None
    region: str | None
    city: str | None
    device: str
    os: str
    browser: str
    is_bot: bool
    referrer: str
    utm_source: str | None
    utm_medium: str | None
    utm_campaign: str | None
    user_agent: str | None


class LinkClicksResponse(BaseModel):
    model_config = ConfigDict(title="LinkShortenerClicks")

    total: int
    items: list[LinkClickItem]
