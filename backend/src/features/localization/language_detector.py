from __future__ import annotations

import re

from langdetect import DetectorFactory, LangDetectException, detect

DetectorFactory.seed = 42


class LanguageDetector:
    def __init__(self) -> None:
        self.supported_languages = {"en", "hi", "te", "ta", "kn", "bn", "ml", "mr", "gu", "pa", "ur", "es"}
        self._language_aliases = {
            "english": "en",
            "hindi": "hi",
            "hinglish": "hi",
            "telugu": "te",
            "tinglish": "te",
            "teluglish": "te",
            "tamil": "ta",
            "tanglish": "ta",
            "spanish": "es",
            "espanol": "es",
        }
        self._language_meta = {
            "en": {"name": "English", "script": "Latin"},
            "hi": {"name": "Hindi", "script": "Devanagari"},
            "te": {"name": "Telugu", "script": "Telugu"},
            "ta": {"name": "Tamil", "script": "Tamil"},
            "kn": {"name": "Kannada", "script": "Kannada"},
            "bn": {"name": "Bengali", "script": "Bengali"},
            "ml": {"name": "Malayalam", "script": "Malayalam"},
            "mr": {"name": "Marathi", "script": "Devanagari"},
            "gu": {"name": "Gujarati", "script": "Gujarati"},
            "pa": {"name": "Punjabi", "script": "Gurmukhi"},
            "ur": {"name": "Urdu", "script": "Perso-Arabic"},
            "es": {"name": "Spanish", "script": "Latin"},
        }
        self._roman_hindi_tokens = {
            "hai", "hain", "kya", "kaise", "nahi", "nahin", "kyu", "kyun", "mujhe", "tum", "aap", "mera",
            "meri", "karo", "karna", "mein", "tha", "thi", "haan", "acha", "batao", "shabdon", "shabdonon",
        }
        self._roman_telugu_tokens = {
            "nenu", "nuvvu", "meeru", "emi", "ela", "enti", "kada", "andi", "ledu", "undi", "avunu",
            "inka", "ippudu", "evaru", "enduku", "matladu", "vinu", "padallo", "vivarinchu",
            # Common Roman Telugu variants seen in mixed English prompts.
            "naku", "naaku", "gurinchi", "cheppu", "cheppandi", "cheyyandi", "telugu", "lo", "ivvandi",
            "chesi", "chala", "elaa", "endhuku", "vishayam", "vivarinchandi",
        }

    def detect_language(self, text: str) -> str:
        if not text or len(text.strip()) < 5:
            return "en"
        try:
            lang = detect(text)
            return lang if lang in self.supported_languages else "en"
        except LangDetectException:
            return "en"

    def resolve_response_language(self, text: str, detected_language: str | None = None) -> dict[str, str]:
        lowered = (text or "").strip().lower()
        explicit = self._extract_explicit_language(lowered)
        if explicit:
            return self._build_resolution(explicit, "explicit_mention")

        transliterated = self._detect_transliterated_language(lowered)
        if transliterated:
            return self._build_resolution(transliterated, "transliterated_input")

        lang = detected_language or self.detect_language(text)
        if lang not in self.supported_languages:
            lang = "en"
        return self._build_resolution(lang, "detected")

    def _extract_explicit_language(self, lowered_text: str) -> str:
        if not lowered_text:
            return ""
        for alias, code in self._language_aliases.items():
            if re.search(rf"\b{re.escape(alias)}\b", lowered_text):
                return code
        return ""

    def _detect_transliterated_language(self, lowered_text: str) -> str:
        latin_tokens = re.findall(r"[a-z]+", lowered_text)
        if len(latin_tokens) < 3:
            return ""
        hi_hits = sum(1 for t in latin_tokens if t in self._roman_hindi_tokens)
        te_hits = sum(1 for t in latin_tokens if t in self._roman_telugu_tokens)
        # Prefer a language only when there is sufficient signal and one side leads.
        if hi_hits >= 2 and hi_hits >= te_hits + 1:
            return "hi"
        if te_hits >= 2 and te_hits >= hi_hits + 1:
            return "te"
        return ""

    def _build_resolution(self, language_code: str, reason: str) -> dict[str, str]:
        meta = self._language_meta.get(language_code, {"name": "English", "script": "Latin"})
        instruction = (
            f"Respond in {meta['name']} using native {meta['script']} script. "
            "Do not use Romanized transliteration unless explicitly requested."
        )
        return {
            "language_code": language_code,
            "language_name": meta["name"],
            "script": meta["script"],
            "reason": reason,
            "instruction": instruction,
        }
