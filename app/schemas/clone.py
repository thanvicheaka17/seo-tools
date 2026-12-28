from pydantic import BaseModel, ConfigDict, Field


class CloneBatchRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    urls: list[str] = Field(..., min_length=1)
    max_pages: int = Field(50, ge=1, le=500, alias="maxPages")
    path_overrides: dict[str, str] | None = Field(None, alias="pathOverrides")


class CloneSiteResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    hostname: str
    final_hostname: str | None = Field(None, serialization_alias="finalHostname")
    output_path: str = Field(serialization_alias="outputPath")
    pages_visited: int = Field(serialization_alias="pagesVisited")
    files_downloaded: int = Field(serialization_alias="filesDownloaded")
    downloadable: bool | None = Field(None, serialization_alias="downloadable")
    error: str | None = None
    truncated: bool = False
    percent: int | None = Field(None, serialization_alias="percent")
    max_pages: int | None = Field(None, serialization_alias="maxPages")
    elapsed_seconds: float | None = Field(None, serialization_alias="elapsedSeconds")


class CloneGroupInfo(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    site_key: str = Field(serialization_alias="siteKey")
    url_count_in_group: int = Field(serialization_alias="urlCountInGroup")
    seeds: list[str]


class CloneGrouping(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    input_urls_after_dedupe: int = Field(serialization_alias="inputUrlsAfterDedupe")
    distinct_site_groups: int = Field(serialization_alias="distinctSiteGroups")
    groups: list[CloneGroupInfo]
    multi_process: bool = Field(serialization_alias="multiProcess")
    note: str


class CloneBatchResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ok: bool = True
    parallel: bool
    max_concurrent: int = Field(serialization_alias="maxConcurrent")
    domains: int
    results: list[CloneSiteResult]
    total_pages_visited: int = Field(serialization_alias="totalPagesVisited")
    total_files_downloaded: int = Field(serialization_alias="totalFilesDownloaded")
    grouping: CloneGrouping
    total_elapsed_seconds: float | None = Field(
        default=None, serialization_alias="totalElapsedSeconds"
    )


class CloneDownloadRequest(BaseModel):
    hostnames: list[str] = Field(..., min_length=1)
