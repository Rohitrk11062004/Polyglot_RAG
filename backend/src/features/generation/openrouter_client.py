from __future__ import annotations

import httpx
import threading

from src.core.logger import log_event
from src.core.settings import settings
from src.features.generation.errors import RateLimitedError
from src.features.generation.http_retry import sleep_before_llm_retry


class OpenRouterClient:
    base_url = "https://openrouter.ai/api/v1/chat/completions"
    _client: httpx.Client | None = None
    _client_lock = threading.RLock()

    @classmethod
    def _get_client(cls) -> httpx.Client:
        with cls._client_lock:
            if cls._client is None:
                cls._client = httpx.Client(timeout=settings.llm_timeout_seconds)
            return cls._client

    def chat(self, prompt: str) -> str:
        if not settings.openrouter_api_key:
            if settings.enable_llm_logging:
                log_event("llm_provider_fallback", provider="openrouter", reason="missing_api_key")
            return prompt[:600]
        payload = {
            "model": settings.openrouter_chat_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        }
        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
        }
        max_attempts = max(1, int(settings.llm_retry_attempts))
        client = self._get_client()
        for attempt in range(1, max_attempts + 1):
            try:
                response = client.post(self.base_url, json=payload, headers=headers)
                response.raise_for_status()
                data = response.json()
                break
            except httpx.HTTPStatusError as e:
                code = e.response.status_code if e.response is not None else 0
                retryable = code in {429, 500, 502, 503, 504}
                if settings.enable_llm_logging:
                    log_event(
                        "llm_provider_retry",
                        provider="openrouter",
                        model=settings.openrouter_chat_model,
                        attempt=attempt,
                        max_attempts=max_attempts,
                        status_code=code,
                        retryable=retryable,
                    )
                if not retryable or attempt >= max_attempts:
                    if settings.enable_llm_logging:
                        log_event("llm_provider_error", provider="openrouter", model=settings.openrouter_chat_model, error=str(e))
                    if code == 429:
                        raise RateLimitedError(provider="openrouter", model=settings.openrouter_chat_model, status_code=code) from e
                    raise
                sleep_before_llm_retry(code, attempt)
            except httpx.RequestError as e:
                if settings.enable_llm_logging:
                    log_event(
                        "llm_provider_retry",
                        provider="openrouter",
                        model=settings.openrouter_chat_model,
                        attempt=attempt,
                        max_attempts=max_attempts,
                        status_code=0,
                        retryable=True,
                    )
                if attempt >= max_attempts:
                    if settings.enable_llm_logging:
                        log_event("llm_provider_error", provider="openrouter", model=settings.openrouter_chat_model, error=str(e))
                    raise
                sleep_before_llm_retry(0, attempt)
        if settings.enable_llm_logging:
            log_event("llm_provider_response", provider="openrouter", model=settings.openrouter_chat_model, status_code=200)
        return data["choices"][0]["message"]["content"]

