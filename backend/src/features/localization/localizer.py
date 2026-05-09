from __future__ import annotations

import numpy as np

from src.core.contracts import LocalizationResult
from src.core.settings import settings
from src.features.generation.llm_client import LLMClient


class Localizer:
    def __init__(self, provider_override: str | None = None) -> None:
        self.llm = LLMClient(provider_override=provider_override)
        self._embedder = None

    def translate(self, canonical_en: str, target_lang: str) -> LocalizationResult:
        if target_lang.lower().startswith("en"):
            return LocalizationResult(text=canonical_en, target_lang="en", drift_score=1.0, passed=True, retries=0)
        translated = self._translate_with_provider(canonical_en, target_lang)
        drift = self.drift_check(canonical_en, translated)
        threshold = self._threshold_for(target_lang)
        retries = 0
        # Simple bounded retry path: if drift is too low, retry once.
        while drift < threshold and retries < settings.localization_retry_limit:
            retries += 1
            translated = self._translate_with_provider(canonical_en, target_lang, retry=True)
            drift = self.drift_check(canonical_en, translated)
        return LocalizationResult(
            text=translated, target_lang=target_lang, drift_score=drift, passed=drift >= threshold, retries=retries
        )

    @staticmethod
    def _token_overlap(canonical_en: str, translated: str) -> float:
        a = set(canonical_en.lower().split())
        b = set(translated.lower().split())
        if not a:
            return 1.0
        return len(a & b) / max(len(a), 1)

    def drift_check(self, canonical_en: str, translated: str) -> float:
        if not settings.localization_drift_use_embedding:
            return self._token_overlap(canonical_en, translated)
        try:
            embedder = self._get_embedder()
            vectors = embedder.encode([canonical_en, translated], normalize_embeddings=True)
            score = float(np.dot(vectors[0], vectors[1]))
            return max(0.0, min(1.0, score))
        except Exception:
            return self._token_overlap(canonical_en, translated)

    def _translate_with_provider(self, canonical_en: str, target_lang: str, retry: bool = False) -> str:
        translated = self.llm.translate(canonical_en, target_lang)
        if not translated.strip():
            suffix = " (retry)" if retry else ""
            return f"[{target_lang}{suffix}] {canonical_en}"
        return translated

    @staticmethod
    def _threshold_for(target_lang: str) -> float:
        lang = target_lang.lower()
        if lang == "hi":
            return settings.localization_drift_threshold_hi
        if lang == "ta":
            return settings.localization_drift_threshold_ta
        if lang == "es":
            return settings.localization_drift_threshold_es
        return settings.localization_drift_threshold

    def _get_embedder(self):
        if self._embedder is None:
            from sentence_transformers import SentenceTransformer  # type: ignore

            self._embedder = SentenceTransformer(settings.localization_embedding_model)
        return self._embedder

