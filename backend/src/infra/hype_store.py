from __future__ import annotations

import json
import os
import threading
from collections.abc import Iterable

import faiss
import numpy as np

from src.core.contracts import Chunk
from src.core.settings import settings
from src.infra.embedder import RetrievalEmbedder


class HyPEVectorStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._embedder = RetrievalEmbedder()
        self._dim = self._embedder.dims
        self._index = faiss.IndexFlatIP(self._dim)
        self._hype_rows: list[dict] = []
        self._load()

    def add_hype_embeddings(self, rows: Iterable[dict]) -> None:
        rows_list = list(rows)
        if not rows_list:
            return
        with self._lock:
            self._hype_rows.extend(rows_list)
            vectors = np.array(self._embedder.embed_many([r["hype_text"] for r in rows_list]), dtype="float32")
            self._index.add(vectors)
            self._persist()

    def search_hype(self, query: str, top_k: int) -> list[Chunk]:
        with self._lock:
            if self._index.ntotal == 0:
                return []
            query_vec = np.array([self._embedder.embed(query)], dtype="float32")
            distances, indices = self._index.search(query_vec, min(top_k, self._index.ntotal))
            hits: list[Chunk] = []
            for idx, dist in zip(indices[0], distances[0]):
                if idx < 0 or idx >= len(self._hype_rows):
                    continue
                row = self._hype_rows[idx]
                chunk = row["chunk"]
                hits.append(Chunk(**{**chunk, "hype_score": float(dist), "score": float(dist)}))
            return hits

    def _persist(self) -> None:
        os.makedirs(os.path.dirname(settings.hype_index_path), exist_ok=True)
        faiss.write_index(self._index, settings.hype_index_path)
        with open(settings.hype_metadata_path, "w", encoding="utf-8") as f:
            json.dump(self._hype_rows, f)

    def _load(self) -> None:
        os.makedirs(os.path.dirname(settings.hype_index_path), exist_ok=True)
        keep_metadata = True
        if os.path.exists(settings.hype_index_path):
            try:
                loaded = faiss.read_index(settings.hype_index_path)
                if int(getattr(loaded, "d", self._dim)) == self._dim:
                    self._index = loaded
                else:
                    self._index = faiss.IndexFlatIP(self._dim)
                    keep_metadata = False
            except Exception:
                self._index = faiss.IndexFlatIP(self._dim)
                keep_metadata = False
        if os.path.exists(settings.hype_metadata_path):
            try:
                if keep_metadata:
                    with open(settings.hype_metadata_path, "r", encoding="utf-8") as f:
                        self._hype_rows = json.load(f)
                else:
                    self._hype_rows = []
            except Exception:
                self._hype_rows = []

    def clear(self) -> None:
        with self._lock:
            self._hype_rows = []
            self._index = faiss.IndexFlatIP(self._dim)
            self._persist()

    def integrity_status(self) -> dict:
        return {
            "index_exists": os.path.exists(settings.hype_index_path),
            "metadata_exists": os.path.exists(settings.hype_metadata_path),
            "index_total": int(self._index.ntotal),
            "metadata_total": len(self._hype_rows),
            "healthy": int(self._index.ntotal) == len(self._hype_rows),
        }

