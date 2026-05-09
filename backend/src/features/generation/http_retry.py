from __future__ import annotations

import time

from src.core.settings import settings


def sleep_before_llm_retry(status_code: int, attempt: int) -> None:
    """Backoff: stronger exponential curve for rate limits."""
    base = float(settings.llm_retry_backoff_seconds)
    cap = float(settings.llm_retry_max_wait_seconds)
    if status_code == 429:
        delay = min(cap, base * (2 ** (attempt - 1)))
    else:
        delay = min(cap, base * attempt)
    time.sleep(delay)
