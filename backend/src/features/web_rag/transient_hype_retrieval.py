"""
Per-query ephemeral HyPE + hybrid retrieval for web chunks (no disk persistence).

Mirrors document RetrievalService fusion: semantic (chunk text) + lexical overlap + HyPE
 hypothetical-question vectors, using the same score weights from settings.
"""

from __future__ import annotations

import hashlib
import threading
import time

from src.core.contracts import Chunk
from src.core.langsmith import ls_span
from src.core.logger import log_event
from src.core.settings import settings
from src.features.generation.hype_generator import HyPEGenerator
from src.infra.embedder import RetrievalEmbedder

import faiss
import numpy as np

_HYPE_CACHE_LOCK = threading.RLock()
_HYPE_CACHE: dict[str, tuple[float, list[str]]] = {}
_EMBEDDER_LOCK = threading.RLock()
_SHARED_EMBEDDER: RetrievalEmbedder | None = None


def _chunk_key(c: Chunk) -> tuple[str, str]:
    cid = str(c.metadata.get("chunk_id") or "").strip()
    if cid:
        return (c.source_url or c.source, cid)
    return (c.source_url or c.source, c.text[:80])


def _merge_scores(
    semantic: list[Chunk], lexical: list[Chunk], hype: list[Chunk]
) -> dict[tuple[str, str], Chunk]:
    merged: dict[tuple[str, str], Chunk] = {}

    def key(item: Chunk) -> tuple[str, str]:
        return _chunk_key(item)

    for item in semantic:
        k = key(item)
        weighted = item.semantic_score * settings.semantic_score_weight
        merged[k] = Chunk(**{**item.__dict__, "score": weighted, "source_mode": "web"})
    for item in lexical:
        k = key(item)
        weighted = item.lexical_score * settings.lexical_score_weight
        existing = merged.get(k)
        if existing:
            total = existing.score + weighted + item.hype_score * settings.hype_score_weight
            merged[k] = Chunk(**{**existing.__dict__, "lexical_score": item.lexical_score, "score": total})
        else:
            merged[k] = Chunk(
                **{
                    **item.__dict__,
                    "semantic_score": 0.0,
                    "hype_score": item.hype_score,
                    "score": weighted,
                    "source_mode": "web",
                }
            )
    for item in hype:
        k = key(item)
        weighted = item.hype_score * settings.hype_score_weight
        existing = merged.get(k)
        if existing:
            merged[k] = Chunk(
                **{
                    **existing.__dict__,
                    "hype_score": max(existing.hype_score, item.hype_score),
                    "score": existing.score + weighted,
                }
            )
        else:
            merged[k] = Chunk(
                **{
                    **item.__dict__,
                    "semantic_score": 0.0,
                    "lexical_score": 0.0,
                    "score": weighted,
                    "source_mode": "web",
                }
            )
    return merged


def _lexical_hits(query: str, chunks: list[Chunk]) -> list[Chunk]:
    query_terms = set(query.lower().split())
    out: list[Chunk] = []
    for c in chunks:
        terms = set(c.text.lower().split())
        overlap = len(query_terms & terms)
        score = overlap / max(len(query_terms), 1)
        out.append(
            Chunk(
                **{
                    **c.__dict__,
                    "lexical_score": score,
                }
            )
        )
    return sorted(out, key=lambda x: x.lexical_score, reverse=True)


def _get_embedder() -> RetrievalEmbedder:
    global _SHARED_EMBEDDER
    with _EMBEDDER_LOCK:
        if _SHARED_EMBEDDER is None:
            _SHARED_EMBEDDER = RetrievalEmbedder()
        return _SHARED_EMBEDDER


def _semantic_hits(query: str, chunks: list[Chunk], top_k: int, embedder: RetrievalEmbedder) -> list[Chunk]:
    if not chunks:
        return []
    qv = np.array([embedder.embed(query)], dtype="float32")
    text_vectors = np.array(embedder.embed_many([c.text for c in chunks]), dtype="float32")
    scored: list[tuple[float, Chunk]] = []
    for i, c in enumerate(chunks):
        sim = float(np.dot(qv[0], text_vectors[i]))
        scored.append((sim, Chunk(**{**c.__dict__, "semantic_score": sim, "score": sim})))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


def _hype_hits(query: str, hype_rows: list[dict], top_k: int, embedder: RetrievalEmbedder) -> list[Chunk]:
    if not hype_rows:
        return []
    dim = embedder.dims
    index = faiss.IndexFlatIP(dim)
    vectors = np.array(embedder.embed_many([r["hype_text"] for r in hype_rows]), dtype="float32")
    index.add(vectors)
    qv = np.array([embedder.embed(query)], dtype="float32")
    distances, indices = index.search(qv, min(top_k, len(hype_rows)))
    hits: list[Chunk] = []
    for idx, dist in zip(indices[0], distances[0]):
        if idx < 0 or idx >= len(hype_rows):
            continue
        row = hype_rows[idx]
        chunk = Chunk(**row["chunk"])
        hits.append(Chunk(**{**chunk.__dict__, "hype_score": float(dist), "score": float(dist)}))
    return hits


def _hype_cache_key(chunk: Chunk) -> str:
    cid = str(chunk.metadata.get("chunk_id") or "").strip()
    base = f"{chunk.source_url or chunk.source}|{cid}|{chunk.text[:500]}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def _hype_cache_get(chunk: Chunk) -> list[str] | None:
    ttl = max(1, int(settings.transient_hype_cache_ttl_seconds))
    key = _hype_cache_key(chunk)
    now = time.time()
    with _HYPE_CACHE_LOCK:
        row = _HYPE_CACHE.get(key)
        if row is None:
            return None
        created_at, questions = row
        if now - created_at > ttl:
            _HYPE_CACHE.pop(key, None)
            return None
        return questions


def _hype_cache_set(chunk: Chunk, questions: list[str]) -> None:
    max_entries = max(16, int(settings.transient_hype_cache_max_entries))
    key = _hype_cache_key(chunk)
    with _HYPE_CACHE_LOCK:
        if len(_HYPE_CACHE) >= max_entries:
            oldest_key = min(_HYPE_CACHE.items(), key=lambda x: x[1][0])[0]
            _HYPE_CACHE.pop(oldest_key, None)
        _HYPE_CACHE[key] = (time.time(), questions)


def retrieve_web_with_transient_hype(
    query: str,
    raw_chunks: list[Chunk],
    hype_generator: HyPEGenerator,
    top_k: int | None = None,
) -> list[Chunk]:
    """
    Rank web chunks with in-memory semantic + lexical + HyPE fusion (ephemeral indexes).
    """
    with ls_span(
        "web_rag.transient_hype_retrieval",
        inputs={"query": query, "raw_chunks": len(raw_chunks)},
        metadata={"component": "web_rag"},
    ):
        k = top_k or settings.top_k
        if not raw_chunks:
            return []
        if not settings.enable_web_hype_retrieval:
            log_event(
                "web_transient_hype_skipped",
                reason="enable_web_hype_retrieval_false",
                raw_chunk_count=len(raw_chunks),
            )
            ranked = sorted(raw_chunks, key=lambda c: c.quality_score or 0.0, reverse=True)[:k]
            return [
                Chunk(
                    **{
                        **c.__dict__,
                        "semantic_score": c.semantic_score,
                        "lexical_score": c.lexical_score,
                        "hype_score": 0.0,
                        "score": c.quality_score or 0.0,
                    }
                )
                for c in ranked
            ]

        prepared: list[Chunk] = []
        for i, c in enumerate(raw_chunks):
            meta = {**c.metadata, "chunk_id": c.metadata.get("chunk_id") or f"web_{i}"}
            prepared.append(Chunk(**{**c.__dict__, "metadata": meta}))

        max_hype = max(1, int(settings.web_hype_max_chunks))
        hype_candidates = sorted(
            prepared,
            key=lambda c: (c.quality_score or 0.0, len(c.text)),
            reverse=True,
        )[:max_hype]

        hype_rows: list[dict] = []
        for c in hype_candidates:
            cached_questions = _hype_cache_get(c)
            questions = cached_questions if cached_questions is not None else hype_generator.generate_for_chunk(c)
            if cached_questions is None:
                _hype_cache_set(c, questions)
            for q in questions:
                hype_rows.append({"hype_text": q, "chunk": c.__dict__})

        log_event(
            "web_transient_hype_built",
            chunk_count=len(prepared),
            hype_vector_count=len(hype_rows),
        )

        embedder = _get_embedder()
        sem = _semantic_hits(query, prepared, max(k * 2, 8), embedder)
        lex = _lexical_hits(query, prepared)
        hype = _hype_hits(query, hype_rows, max(k * 2, settings.hype_query_top_k), embedder)

        merged = _merge_scores(sem, lex, hype)
        ranked = sorted(merged.values(), key=lambda c: c.score, reverse=True)[:k]

        if settings.use_llm_rerank:
            query_terms = set(query.lower().split())
            scored = []
            for c in ranked:
                overlap = len(query_terms & set(c.text.lower().split()))
                scored.append((overlap, c))
            ranked = [c for _, c in sorted(scored, key=lambda x: x[0], reverse=True)]

        return ranked
