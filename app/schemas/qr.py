from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class QRCreate(BaseModel):
    model_config = ConfigDict(
        title="QRGeneratorCreate",
        json_schema_extra={
            "examples": [
                {"content": "https://example.com"},
            ]
        },
    )

    content: str


class QRResponse(BaseModel):
    model_config = ConfigDict(title="QRGenerator", from_attributes=True, populate_by_name=True)

    id: int
    content: str
    image_path: str
    downloads: int
    created_at: datetime | None = Field(default=None, serialization_alias="createdAt")


class QRAnalyticsResponse(BaseModel):
    model_config = ConfigDict(
        title="QRGeneratorAnalytics", from_attributes=True, populate_by_name=True
    )

    id: int
    qr_id: int
    ip: str | None = None
    country: str | None = None
    created_at: datetime | None = Field(default=None, serialization_alias="createdAt")
