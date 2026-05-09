import os
import re
import sqlite3
import threading
from collections.abc import Iterable

from src.core.contracts import Chunk
from src.core.settings import settings


class InMemoryLexicalStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        os.makedirs(os.path.dirname(settings.lexical_db_path), exist_ok=True)
        self._conn = sqlite3.connect(settings.lexical_db_path, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chunk_id TEXT,
                source TEXT,
                text TEXT,
                page INTEGER,
                language TEXT,
                source_url TEXT,
                quality_score REAL,
                source_mode TEXT
            )
            """
        )
        # FTS index for fast lexical retrieval.
        self._conn.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts
            USING fts5(chunk_id, source, text)
            """
        )
        try:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN chunk_id TEXT")
        except Exception:
            pass
        self._conn.commit()
        self._rebuild_fts()

    def add(self, chunks: Iterable[Chunk]) -> None:
        rows = [
            (
                c.metadata.get("chunk_id"),
                c.source,
                c.text,
                c.page,
                c.language,
                c.source_url,
                c.quality_score,
                c.source_mode,
            )
            for c in chunks
        ]
        with self._lock:
            self._conn.executemany(
                "INSERT INTO chunks (chunk_id, source, text, page, language, source_url, quality_score, source_mode) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
            self._conn.executemany(
                "INSERT INTO chunks_fts (chunk_id, source, text) VALUES (?, ?, ?)",
                [(chunk_id, source, text) for chunk_id, source, text, *_ in rows],
            )
            self._conn.commit()

    def search(self, query: str, top_k: int) -> list[Chunk]:
        query_terms = self._query_terms(query)
        if not query_terms:
            return []
        fts_query = " OR ".join(query_terms)
        scored: list[tuple[float, Chunk]] = []
        with self._lock:
            cursor = self._conn.execute(
                """
                SELECT c.chunk_id, c.source, c.text, c.page, c.language, c.source_url, c.quality_score, c.source_mode, bm25(chunks_fts) AS rank
                FROM chunks_fts
                JOIN chunks c ON c.rowid = chunks_fts.rowid
                WHERE chunks_fts MATCH ?
                ORDER BY rank
                LIMIT ?
                """,
                (fts_query, max(top_k * 5, 50)),
            )
            for chunk_id, source, text, page, language, source_url, quality_score, source_mode, _ in cursor.fetchall():
                chunk = Chunk(
                    text=text,
                    source=source,
                    page=page,
                    language=language or "en",
                    source_url=source_url,
                    quality_score=quality_score,
                    source_mode=source_mode or "doc",
                    metadata={"chunk_id": chunk_id} if chunk_id else {},
                )
                terms = set(re.findall(r"\w+", text.lower(), flags=re.UNICODE))
                overlap = len(query_terms & terms)
                score = overlap / max(len(query_terms), 1)
                scored.append((score, Chunk(**{**chunk.__dict__, "lexical_score": score})))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:top_k]]

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

    def clear(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM chunks")
            self._conn.execute("DELETE FROM chunks_fts")
            self._conn.commit()

    def integrity_status(self) -> dict:
        try:
            cursor = self._conn.execute("SELECT COUNT(*) FROM chunks")
            total = int(cursor.fetchone()[0])
            return {"db_path": settings.lexical_db_path, "row_count": total, "healthy": True}
        except Exception:
            return {"db_path": settings.lexical_db_path, "row_count": 0, "healthy": False}

    @staticmethod
    def _query_terms(query: str) -> set[str]:
        return {t for t in re.findall(r"\w+", (query or "").lower(), flags=re.UNICODE) if len(t) > 1}

    def _rebuild_fts(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM chunks_fts")
            self._conn.execute(
                """
                INSERT INTO chunks_fts(rowid, chunk_id, source, text)
                SELECT rowid, chunk_id, source, text FROM chunks
                """
            )
            self._conn.commit()

