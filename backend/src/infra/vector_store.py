from __future__ import annotations

import json
import math
import os
import threading
from collections.abc import Iterable

import faiss
import numpy as np

from src.core.contracts import Chunk
from src.core.settings import settings
from src.infra.embedder import RetrievalEmbedder


class InMemoryVectorStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._chunks: list[Chunk] = []
        self._embedder = RetrievalEmbedder()
        self._dim = self._embedder.dims
        self._index = faiss.IndexFlatIP(self._dim)
        self._load()

    def add(self, chunks: Iterable[Chunk]) -> None:
        chunk_list = [self._with_chunk_id(c) for c in chunks]
        if not chunk_list:
            return
        with self._lock:
            self._chunks.extend(chunk_list)
            vectors = np.array(self._embedder.embed_many([c.text for c in chunk_list]), dtype="float32")
            self._index.add(vectors)
            self._persist()

    def _with_chunk_id(self, chunk: Chunk) -> Chunk:
        if chunk.metadata.get("chunk_id"):
            return chunk
        chunk_id = f"c{len(self._chunks)}"
        metadata = {**chunk.metadata, "chunk_id": chunk_id}
        return Chunk(**{**chunk.__dict__, "metadata": metadata})

    def search(self, query: str, top_k: int) -> list[Chunk]:
        with self._lock:
            if self._index.ntotal == 0:
                return []
            query_vec = np.array([self._embedder.embed(query)], dtype="float32")
            distances, indices = self._index.search(query_vec, min(top_k, self._index.ntotal))
            scored: list[Chunk] = []
            for idx, distance in zip(indices[0], distances[0]):
                if idx < 0 or idx >= len(self._chunks):
                    continue
                chunk = self._chunks[idx]
                score = float(distance)
                scored.append(
                    Chunk(
                        **{**chunk.__dict__, "semantic_score": score, "score": score},
                    )
                )
            return scored[:top_k]

    def _persist(self) -> None:
        os.makedirs(os.path.dirname(settings.vector_index_path), exist_ok=True)
        faiss.write_index(self._index, settings.vector_index_path)
        with open(settings.vector_metadata_path, "w", encoding="utf-8") as f:
            json.dump([c.__dict__ for c in self._chunks], f)

    def _load(self) -> None:
        os.makedirs(os.path.dirname(settings.vector_index_path), exist_ok=True)
        keep_metadata = True
        if os.path.exists(settings.vector_index_path):
            try:
                loaded = faiss.read_index(settings.vector_index_path)
                if int(getattr(loaded, "d", self._dim)) == self._dim:
                    self._index = loaded
                else:
                    self._index = faiss.IndexFlatIP(self._dim)
                    keep_metadata = False
            except Exception:
                self._index = faiss.IndexFlatIP(self._dim)
                keep_metadata = False
        if os.path.exists(settings.vector_metadata_path):
            try:
                if keep_metadata:
                    with open(settings.vector_metadata_path, "r", encoding="utf-8") as f:
                        rows = json.load(f)
                    self._chunks = [Chunk(**row) for row in rows]
                else:
                    self._chunks = []
            except Exception:
                self._chunks = []

    def clear(self) -> None:
        with self._lock:
            self._chunks = []
            self._index = faiss.IndexFlatIP(self._dim)
            self._persist()

    def integrity_status(self) -> dict:
        return {
            "index_exists": os.path.exists(settings.vector_index_path),
            "metadata_exists": os.path.exists(settings.vector_metadata_path),
            "index_total": int(self._index.ntotal),
            "metadata_total": len(self._chunks),
            "healthy": int(self._index.ntotal) == len(self._chunks),
        }

    @staticmethod
    def cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a)) or 1.0
        nb = math.sqrt(sum(y * y for y in b)) or 1.0
        return dot / (na * nb)

