from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class Chunk:
    text: str
    source: str
    page: int | None = None
    language: str = "en"
    source_url: str | None = None
    quality_score: float | None = None
    source_mode: Literal["doc", "web"] = "doc"
    semantic_score: float = 0.0
    hype_score: float = 0.0
    lexical_score: float = 0.0
    score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalResult:
    chunks: list[Chunk]
    no_info: bool = False


@dataclass(frozen=True)
class ConstraintSpec:
    exact_word_count: int | None = None
    min_word_count: int = 0
    max_word_count: int = 10_000
    required_item_count: int | None = None
    required_sections: list[str] = field(default_factory=list)
    format_type: Literal["free", "mcq", "bullet", "numbered"] = "free"


@dataclass(frozen=True)
class ReliabilityResult:
    final_output: str
    attempts: int
    passed: bool
    failure_class: str = "none"


@dataclass(frozen=True)
class LocalizationResult:
    text: str
    target_lang: str
    drift_score: float
    passed: bool
    retries: int = 0

