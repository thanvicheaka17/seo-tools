from pydantic import BaseModel, ConfigDict, Field


class CloakingConfig(BaseModel):
    user_agent: list[str] = Field(serialization_alias="userAgent")
    referrer: list[str]
    js: list[str]


class CloakingSummary(BaseModel):
    status: str
    confidence: float
    risk: str


class CloakingTestResult(BaseModel):
    test: str
    similarity: float
    status: str
    reason: str


class CloakingScanResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    url: str
    config: CloakingConfig
    summary: CloakingSummary
    results: list[CloakingTestResult]
