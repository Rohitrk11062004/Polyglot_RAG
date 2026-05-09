from typing import Literal

from pydantic import BaseModel, Field


class IndexJobRequest(BaseModel):
    source: str = Field(min_length=1)
    text: str = Field(min_length=1)
    methodology: Literal["hype", "baseline", "hyde"] = "hype"


class UploadWorkerFile(BaseModel):
    filename: str
    content_base64: str
    content_type: str = "application/octet-stream"


class UploadJobRequest(BaseModel):
    files: list[UploadWorkerFile] = Field(min_length=1)
    methodology: Literal["hype", "baseline", "hyde"] = "hype"
    # When true (default), match POST /upload: new indexing run replaces the persisted corpus.
    replace_existing: bool = True


class IndexJobSubmitResponse(BaseModel):
    job_id: str
    status: str


class IndexJobStatusResponse(BaseModel):
    job_id: str
    status: str
    result: dict
    error: str

