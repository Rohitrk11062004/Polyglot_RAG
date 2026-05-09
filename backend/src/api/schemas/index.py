from pydantic import BaseModel, Field
from typing import Literal


class IndexRequest(BaseModel):
    source: str = Field(min_length=1)
    text: str = Field(min_length=1)
    methodology: Literal["hype", "baseline", "hyde"] = "hype"


class IndexResponse(BaseModel):
    indexed_chunks: int
    source: str
    latency_ms: float | None = None

