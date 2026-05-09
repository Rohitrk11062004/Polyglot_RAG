import hashlib
import threading
import time

from src.features.generation.client_factory import get_generation_client
from src.core.logger import clip_text, log_event
from src.core.langsmith import ls_span
from src.core.settings import settings


class LLMClient:
    def __init__(self, provider_override: str | None = None) -> None:
        self._provider = (provider_override or settings.llm_provider).lower()
        self._client = get_generation_client(self._provider)
        self._cache_lock = threading.RLock()
        self._cache: dict[str, tuple[float, str]] = {}

    def _cache_key(self, task: str, payload: str) -> str:
        raw = f"{self._provider}|{task}|{payload}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _cache_get(self, key: str) -> str | None:
        if not settings.enable_llm_prompt_cache:
            return None
        ttl = max(1, int(settings.llm_prompt_cache_ttl_seconds))
        now = time.time()
        with self._cache_lock:
            row = self._cache.get(key)
            if row is None:
                return None
            created_at, value = row
            if now - created_at > ttl:
                self._cache.pop(key, None)
                return None
            return value

    def _cache_set(self, key: str, value: str) -> None:
        if not settings.enable_llm_prompt_cache:
            return
        max_entries = max(16, int(settings.llm_prompt_cache_max_entries))
        with self._cache_lock:
            if len(self._cache) >= max_entries:
                oldest_key = min(self._cache.items(), key=lambda x: x[1][0])[0]
                self._cache.pop(oldest_key, None)
            self._cache[key] = (time.time(), value)

    def generate(self, prompt: str) -> str:
        cache_key = self._cache_key("generate", prompt)
        cached = self._cache_get(cache_key)
        if cached is not None:
            if settings.enable_llm_logging:
                log_event("llm_generate_cache_hit", provider=self._provider)
            return cached
        with ls_span(
            "llm.generate",
            inputs={"provider": self._provider, "prompt_preview": clip_text(prompt, 500)},
            metadata={"component": "llm_client"},
        ):
            if settings.enable_llm_logging:
                log_event(
                    "llm_generate_request",
                    provider=self._provider,
                    prompt_preview=clip_text(prompt, settings.log_payload_preview_chars),
                )
            answer = self._client.chat(prompt)
            if settings.enable_llm_logging:
                log_event(
                    "llm_generate_response",
                    provider=self._provider,
                    answer_preview=clip_text(answer, settings.log_payload_preview_chars),
                )
        self._cache_set(cache_key, answer)
        return answer

    def translate(self, text: str, target_lang: str) -> str:
        translation_prompt = (
            f"Translate the following English text to {target_lang}. "
            "Preserve facts exactly and do not add/remove information. "
            "Do not add greetings, thanks, or other preamble that is not in the source.\n\n"
            f"{text}"
        )
        cache_key = self._cache_key("translate", translation_prompt)
        cached = self._cache_get(cache_key)
        if cached is not None:
            if settings.enable_llm_logging:
                log_event("llm_translate_cache_hit", provider=self._provider, target_lang=target_lang)
            return cached
        with ls_span(
            "llm.translate",
            inputs={"provider": self._provider, "target_lang": target_lang, "input_preview": clip_text(text, 500)},
            metadata={"component": "llm_client"},
        ):
            if settings.enable_llm_logging:
                log_event(
                    "llm_translate_request",
                    provider=self._provider,
                    target_lang=target_lang,
                    input_preview=clip_text(text, settings.log_payload_preview_chars),
                    prompt_preview=clip_text(translation_prompt, settings.log_payload_preview_chars),
                )
            answer = self._client.chat(translation_prompt)
            if settings.enable_llm_logging:
                log_event(
                    "llm_translate_response",
                    provider=self._provider,
                    target_lang=target_lang,
                    answer_preview=clip_text(answer, settings.log_payload_preview_chars),
                )
        self._cache_set(cache_key, answer)
        return answer

