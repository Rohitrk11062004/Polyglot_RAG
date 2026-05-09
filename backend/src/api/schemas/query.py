from pydantic import BaseModel, Field
from typing import Literal


class QueryRequest(BaseModel):
    query: str = Field(min_length=1)
    conversation_id: str | None = None
    source_mode: str = "documents"
    target_lang: str | None = None
    exact_word_count: int | None = None
    required_item_count: int | None = None
    format_type: Literal["free", "mcq", "bullet", "numbered"] = "free"
    methodology: Literal["hype", "baseline", "hyde"] = "hype"
    llm_provider: Literal["groq", "openrouter"] | None = None


class QueryResponse(BaseModel):
    answer: str
    no_info: bool
    reliability_passed: bool
    citation_passed: bool
    drift_score: float
    sources: list[dict] = Field(default_factory=list)
    methodology: Literal["hype", "baseline", "hyde"] | None = None
    request_id: str | None = None
    latency_ms: float | None = None
    retrieval_latency_ms: float | None = None
    score_breakdown: list[dict] = Field(default_factory=list)
    reliability: dict = Field(default_factory=dict)
    citation: dict = Field(default_factory=dict)
    localization: dict = Field(default_factory=dict)
    stage_latencies_ms: dict = Field(default_factory=dict)
    overall_confidence: float | None = None
    confidence_badge: str | None = None
    faithfulness_score: float | None = None
    usefulness_score: float | None = None
    judge: dict = Field(default_factory=dict)
    grounding: dict = Field(default_factory=dict)
    citations: dict = Field(default_factory=dict)

