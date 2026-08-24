from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class AmpSiteInfo(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    hostname: str
    has_index: bool = Field(serialization_alias="hasIndex")
    size_bytes: int = Field(serialization_alias="sizeBytes")
    amp_fixed: bool = Field(serialization_alias="ampFixed")
    amp_size_bytes: Optional[int] = Field(default=None, serialization_alias="ampSizeBytes")


class AmpSitesResponse(BaseModel):
    sites: list[AmpSiteInfo]


class AmpFixResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    hostname: str
    output_path: str = Field(serialization_alias="outputPath")
    assets_copied: int = Field(serialization_alias="assetsCopied")
    assets_missing: int = Field(serialization_alias="assetsMissing")
    html_size_bytes: int = Field(serialization_alias="htmlSizeBytes")


class AmpValidationIssue(BaseModel):
    line: Optional[int] = None
    col: Optional[int] = None
    code: str = ""
    message: str = ""
    severity: str = "ERROR"


class AmpValidationResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    hostname: Optional[str] = None
    status: str
    message: Optional[str] = None
    errors: list[AmpValidationIssue]
    warnings: list[AmpValidationIssue]
    error_count: int = Field(serialization_alias="errorCount")
    warning_count: int = Field(serialization_alias="warningCount")
    file_size_bytes: Optional[int] = Field(default=None, serialization_alias="fileSizeBytes")
    ignored_css_count: int = Field(default=0, serialization_alias="ignoredCssCount")


class AmpProcessRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    hostnames: list[str]
    fix: bool = True
    should_validate: bool = Field(default=True, alias="validate", serialization_alias="validate")


class AmpValidateHtmlRequest(BaseModel):
    html: str


class AmpSiteProcessResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    hostname: str
    fix: Optional[AmpFixResult] = None
    validation: Optional[AmpValidationResult] = None
    error: Optional[str] = None


class AmpProcessResponse(BaseModel):
    ok: bool
    total: int
    passed: int
    failed: int
    results: list[AmpSiteProcessResult]


class AmpDownloadRequest(BaseModel):
    hostnames: list[str]


class AmpUploadResponse(AmpProcessResponse):
    model_config = ConfigDict(populate_by_name=True)

    session_id: str = Field(serialization_alias="sessionId")
    filename: Optional[str] = None
    file_type: Optional[str] = Field(default=None, serialization_alias="fileType")


class AmpInspectUploadResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    filename: str
    file_type: str = Field(serialization_alias="fileType")
    sites: list[str]
    total_bytes: int = Field(serialization_alias="totalBytes")


class AmpUploadDownloadRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    session_id: str = Field(alias="sessionId", serialization_alias="sessionId")
    hostnames: list[str] = Field(default_factory=list)
