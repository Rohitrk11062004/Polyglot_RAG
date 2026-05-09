"""HyDE: query-time hypothetical passage drives dense retrieval; no HyPE index at query time."""

from __future__ import annotations

from src.features.generation.llm_client import LLMClient

NAME = "hyde"
USE_HYPE_INDEX = False
BUILD_HYPE_AT_INDEX = False


def fusion_weights() -> dict[str, float]:
    return {"semantic": 1.0, "lexical": 0.0, "hype": 0.0}


def semantic_query_for_dense(query: str, llm: LLMClient) -> str:
    prompt = (
        "Write a concise factual passage (4-6 sentences) that could answer this question.\n"
        "Do not mention uncertainty, and do not include bullet points.\n\n"
        f"Question: {query}"
    )
    try:
        generated = (llm.generate(prompt) or "").strip()
        return generated or query
    except Exception:
        return query
