from __future__ import annotations

import json
import logging
import os
import re
from datetime import UTC, datetime
from typing import Any

from src.core.settings import settings


logger = logging.getLogger("hype_backend")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))

_SECRET_PATTERNS = [
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{8,}"),
    re.compile(r"(?i)(sk-[A-Za-z0-9_\-]{8,})"),
    re.compile(r"(?i)(gsk_[A-Za-z0-9]{8,})"),
    re.compile(r"(?i)(api[_-]?key\"?\s*[:=]\s*\"?)([^\",}\s]{6,})"),
]


def _redact_text(text: str) -> str:
    redacted = text
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(r"\1[REDACTED]", redacted)
    return redacted


def sanitize(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: sanitize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize(v) for v in value]
    if isinstance(value, tuple):
        return tuple(sanitize(v) for v in value)
    if isinstance(value, str):
        return _redact_text(value)
    return value


def _append_jsonl(path: str, payload: dict[str, Any]) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=True) + "\n")
    except Exception:
        # Logging must never break request flow.
        pass


def log_event(event: str, **kwargs) -> None:
    payload = sanitize(
        {
            "ts_utc": datetime.now(UTC).isoformat(),
            "app_env": settings.app_env,
            "event": event,
            **kwargs,
        }
    )
    line = json.dumps(payload, ensure_ascii=True)
    if settings.enable_console_logging:
        print(line, flush=True)
    logger.info(line)
    if settings.enable_file_logging:
        if event.startswith("http_"):
            _append_jsonl(settings.log_http_file_path, payload)
        if event.startswith("llm_") or event.startswith("generation_"):
            _append_jsonl(settings.log_llm_file_path, payload)
        if event.startswith("web_"):
            _append_jsonl(settings.log_web_file_path, payload)


def clip_text(value: Any, max_chars: int) -> str:
    text = sanitize(str(value) if value is not None else "")
    if len(text) <= max_chars:
        return text
    return f"{text[:max_chars]}... [truncated {len(text) - max_chars} chars]"


def http_body_log_preview(content_type: str | None, body: bytes, max_chars: int) -> str:
    """Avoid dumping binary upload payloads into JSONL logs."""
    ct = (content_type or "").lower()
    if "multipart/form-data" in ct:
        try:
            head = body[: min(len(body), 200_000)].decode("utf-8", errors="ignore")
            field_names = sorted(set(re.findall(r'name="([^"]+)"', head)))
            filenames = re.findall(r'filename="([^"]*)"', head)
            uniq_files: list[str] = []
            seen: set[str] = set()
            for fn in filenames:
                label = fn.strip() or "(unnamed)"
                if label not in seen:
                    seen.add(label)
                    uniq_files.append(label)
            summary = (
                f"[multipart/form-data redacted {len(body)} bytes; "
                f"fields={field_names[:16]}; files={uniq_files[:32]}]"
            )
            return clip_text(summary, max_chars)
        except Exception:
            return clip_text(f"[multipart/form-data redacted {len(body)} bytes]", max_chars)
    return clip_text(body.decode("utf-8", errors="ignore"), max_chars)

