"""Score fusion and light reranking shared by document retrieval methodologies."""

from __future__ import annotations

from src.core.contracts import Chunk


def chunk_key(item: Chunk) -> tuple[str, str]:
    chunk_id = str(item.metadata.get("chunk_id") or "").strip()
    if chunk_id:
        return (item.source, chunk_id)
    return (item.source, item.text)


def merge_scores(
    semantic: list[Chunk],
    lexical: list[Chunk],
    hype: list[Chunk],
    weights: dict[str, float],
) -> dict[tuple[str, str], Chunk]:
    merged: dict[tuple[str, str], Chunk] = {}
    w_sem = weights["semantic"]
    w_lex = weights["lexical"]
    w_hype = weights["hype"]

    for item in semantic:
        key = chunk_key(item)
        weighted = item.semantic_score * w_sem
        merged[key] = Chunk(**{**item.__dict__, "score": weighted, "source_mode": item.source_mode or "doc"})
    for item in lexical:
        key = chunk_key(item)
        existing = merged.get(key)
        weighted = item.lexical_score * w_lex
        if existing:
            total = existing.score + weighted + item.hype_score * w_hype
            merged[key] = Chunk(**{**existing.__dict__, "lexical_score": item.lexical_score, "score": total})
        else:
            merged[key] = Chunk(
                **{
                    **item.__dict__,
                    "semantic_score": 0.0,
                    "hype_score": item.hype_score,
                    "score": weighted,
                    "source_mode": item.source_mode or "doc",
                }
            )
    for item in hype:
        key = chunk_key(item)
        weighted = item.hype_score * w_hype
        existing = merged.get(key)
        if existing:
            merged[key] = Chunk(
                **{
                    **existing.__dict__,
                    "hype_score": max(existing.hype_score, item.hype_score),
                    "score": existing.score + weighted,
                }
            )
        else:
            merged[key] = Chunk(
                **{
                    **item.__dict__,
                    "semantic_score": 0.0,
                    "lexical_score": 0.0,
                    "score": weighted,
                    "source_mode": item.source_mode or "doc",
                }
            )
    return merged


def normalize_scores(chunks: list[Chunk]) -> list[Chunk]:
    if not chunks:
        return []
    scores = [c.score for c in chunks]
    lo, hi = min(scores), max(scores)
    if hi == lo:
        return [Chunk(**{**c.__dict__, "score": 1.0}) for c in chunks]
    return [Chunk(**{**c.__dict__, "score": (c.score - lo) / (hi - lo)}) for c in chunks]


def llm_rerank(query: str, chunks: list[Chunk]) -> list[Chunk]:
    query_terms = set(query.lower().split())
    scored = []
    for c in chunks:
        overlap = len(query_terms & set(c.text.lower().split()))
        scored.append((overlap, c))
    return [c for _, c in sorted(scored, key=lambda x: x[0], reverse=True)]
