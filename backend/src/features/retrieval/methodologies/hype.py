"""HyPE: dense + lexical + offline hypothetical-question index fusion."""

from __future__ import annotations

from src.core.settings import settings
from src.features.generation.llm_client import LLMClient

NAME = "hype"
USE_HYPE_INDEX = True
BUILD_HYPE_AT_INDEX = True


def fusion_weights() -> dict[str, float]:
    return {
        "semantic": settings.semantic_score_weight,
        "lexical": settings.lexical_score_weight,
        "hype": settings.hype_score_weight,
    }


def semantic_query_for_dense(query: str, _llm: LLMClient) -> str:
    return query
