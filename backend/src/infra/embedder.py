from __future__ import annotations

import hashlib
import math
import threading
import time

import torch

from src.core.settings import settings


class SimpleEmbedder:
    """Deterministic lightweight embedder fallback for local/offline safety."""

    def __init__(self, dims: int = 32) -> None:
        self.dims = dims

    def embed(self, text: str, dims: int | None = None) -> list[float]:
        width = int(dims or self.dims)
        vec = [0.0] * width
        for idx, token in enumerate(text.lower().split()):
            slot = idx % width
            vec[slot] += (sum(ord(c) for c in token) % 97) / 97.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]


class RetrievalEmbedder:
    """
    Multilingual semantic embedder for retrieval, with deterministic fallback.
    """

    def __init__(self) -> None:
        self._fallback = SimpleEmbedder()
        self._st = None
        self._dims = self._fallback.dims
        self._use_fallback = False
        self._cache_lock = threading.RLock()
        self._query_cache: dict[str, tuple[float, list[float]]] = {}
        self._initialize()

    @property
    def dims(self) -> int:
        return self._dims

    def embed(self, text: str) -> list[float]:
        cached = self._cache_get(text)
        if cached is not None:
            return cached
        if self._use_fallback:
            vec = self._fallback.embed(text, self._dims)
            self._cache_set(text, vec)
            return vec
        vec = self._st.encode([text], normalize_embeddings=True)[0]
        out = [float(x) for x in vec]
        self._cache_set(text, out)
        return out

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self._use_fallback:
            return [self._fallback.embed(t, self._dims) for t in texts]
        batch_size = max(1, int(settings.retrieval_embedding_batch_size))
        all_vectors: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            vectors = self._encode_with_backoff(batch, batch_size)
            all_vectors.extend(vectors)
        return all_vectors

    def _encode_with_backoff(self, texts: list[str], initial_batch_size: int) -> list[list[float]]:
        current = max(1, initial_batch_size)
        while True:
            try:
                vectors = self._st.encode(texts, normalize_embeddings=True, batch_size=current)
                return [[float(x) for x in vec] for vec in vectors]
            except RuntimeError as e:
                msg = str(e).lower()
                if "out of memory" not in msg and "not enough memory" not in msg:
                    raise
                if current <= 1:
                    # Last resort: deterministic fallback for this payload only.
                    return [self._fallback.embed(t, self._dims) for t in texts]
                current = max(1, math.floor(current / 2))
                try:
                    torch.cuda.empty_cache()
                except Exception:
                    pass

    def _cache_key(self, text: str) -> str:
        normalized = " ".join((text or "").strip().lower().split())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def _cache_get(self, text: str) -> list[float] | None:
        if not settings.enable_query_embedding_cache:
            return None
        ttl = max(1, int(settings.query_embedding_cache_ttl_seconds))
        key = self._cache_key(text)
        now = time.time()
        with self._cache_lock:
            row = self._query_cache.get(key)
            if row is None:
                return None
            created_at, vec = row
            if now - created_at > ttl:
                self._query_cache.pop(key, None)
                return None
            return vec

    def _cache_set(self, text: str, vec: list[float]) -> None:
        if not settings.enable_query_embedding_cache:
            return
        max_entries = max(32, int(settings.query_embedding_cache_max_entries))
        key = self._cache_key(text)
        with self._cache_lock:
            if len(self._query_cache) >= max_entries:
                oldest_key = min(self._query_cache.items(), key=lambda x: x[1][0])[0]
                self._query_cache.pop(oldest_key, None)
            self._query_cache[key] = (time.time(), vec)

    def _initialize(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore

            # Windows stability: avoid rare access violations from native thread pools
            # during test runs / repeated model init by limiting intra-op parallelism.
            try:
                torch.set_num_threads(1)
                torch.set_num_interop_threads(1)
            except Exception:
                pass

            self._st = SentenceTransformer(settings.retrieval_embedding_model)
            probe = self._st.encode(["embedding probe"], normalize_embeddings=True)[0]
            self._dims = int(len(probe))
        except Exception:
            self._st = None
            self._dims = self._fallback.dims
            self._use_fallback = True

