"""Baseline / naive retrieval: chunk embeddings + lexical; no HyPE index at query time."""

from __future__ import annotations

from src.core.settings import settings
from src.features.generation.llm_client import LLMClient

NAME = "baseline"
USE_HYPE_INDEX = False
BUILD_HYPE_AT_INDEX = False


def fusion_weights() -> dict[str, float]:
    total = settings.semantic_score_weight + settings.lexical_score_weight
    if total <= 0:
        return {"semantic": 1.0, "lexical": 0.0, "hype": 0.0}
    return {
        "semantic": settings.semantic_score_weight / total,
        "lexical": settings.lexical_score_weight / total,
        "hype": 0.0,
    }


def semantic_query_for_dense(query: str, _llm: LLMClient) -> str:
    return query
