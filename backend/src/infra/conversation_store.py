from __future__ import annotations

import os
import sqlite3
from datetime import UTC, datetime
from uuid import uuid4

from src.core.settings import settings


class ConversationStore:
    def __init__(self) -> None:
        db_path = getattr(settings, "conversation_db_path", "backend/data/processed/conversations.db")
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT PRIMARY KEY,
                title TEXT,
                created_at TEXT
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT,
                role TEXT,
                content TEXT,
                created_at TEXT
            )
            """
        )
        self._conn.commit()

    def create_conversation(self, title: str = "New Chat") -> str:
        cid = str(uuid4())
        now = datetime.now(UTC).isoformat()
        self._conn.execute(
            "INSERT INTO conversations (conversation_id, title, created_at) VALUES (?, ?, ?)",
            (cid, title, now),
        )
        self._conn.commit()
        return cid

    def add_message(self, conversation_id: str, role: str, content: str) -> None:
        now = datetime.now(UTC).isoformat()
        self._conn.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (conversation_id, role, content, now),
        )
        self._conn.commit()

    def get_messages(self, conversation_id: str, limit: int = 100) -> list[dict]:
        cursor = self._conn.execute(
            "SELECT role, content, created_at FROM messages WHERE conversation_id=? ORDER BY id ASC LIMIT ?",
            (conversation_id, limit),
        )
        return [{"role": r, "content": c, "created_at": t} for r, c, t in cursor.fetchall()]

    def list_conversations(self, limit: int = 50) -> list[dict]:
        cursor = self._conn.execute(
            "SELECT conversation_id, title, created_at FROM conversations ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        return [{"conversation_id": cid, "title": title, "created_at": created} for cid, title, created in cursor.fetchall()]

    def delete_conversation(self, conversation_id: str) -> None:
        self._conn.execute("DELETE FROM messages WHERE conversation_id=?", (conversation_id,))
        self._conn.execute("DELETE FROM conversations WHERE conversation_id=?", (conversation_id,))
        self._conn.commit()

    def clear(self) -> None:
        self._conn.execute("DELETE FROM messages")
        self._conn.execute("DELETE FROM conversations")
        self._conn.commit()

