from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any

from src.core.settings import settings


class EvalLogger:
    """Append-only JSONL logger for per-query evaluation telemetry."""

    def __init__(self, log_path: str | None = None) -> None:
        self.log_path = log_path or settings.eval_log_path
        self.json_path = settings.eval_json_path

    def write(self, payload: dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        envelope = {
            "ts_utc": datetime.now(UTC).isoformat(),
            **payload,
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(envelope, ensure_ascii=False) + "\n")
        self._write_json_mirror(envelope)

    def _write_json_mirror(self, envelope: dict[str, Any]) -> None:
        if not self.json_path:
            return
        os.makedirs(os.path.dirname(self.json_path), exist_ok=True)
        rows: list[dict[str, Any]] = []
        if os.path.exists(self.json_path):
            try:
                with open(self.json_path, "r", encoding="utf-8") as f:
                    parsed = json.load(f)
                if isinstance(parsed, list):
                    rows = [x for x in parsed if isinstance(x, dict)]
            except Exception:
                rows = []
        rows.append(envelope)
        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=2)

