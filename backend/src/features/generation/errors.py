from __future__ import annotations


class RateLimitedError(RuntimeError):
    def __init__(self, provider: str, model: str, status_code: int = 429, message: str | None = None) -> None:
        self.provider = provider
        self.model = model
        self.status_code = status_code
        super().__init__(message or f"LLM provider rate limited: provider={provider} model={model} status_code={status_code}")

