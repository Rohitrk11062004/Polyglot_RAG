from __future__ import annotations

import re
import threading
import time

from src.core.contracts import Chunk
from src.core.settings import settings
from src.features.generation.llm_client import LLMClient


class HyPEGenerator:
    """Offline hypothetical questions per chunk; throttled to reduce provider rate limits."""

    _interval_lock = threading.Lock()
    _next_llm_at: float = 0.0

    def __init__(self) -> None:
        self.llm = LLMClient()

    def _throttle(self) -> None:
        # When HyPE generation is parallelized (chunk-level), a global sleep-based throttle
        # becomes a hard serialization point. In that case, rely on provider retries +
        # adaptive concurrency reduction in the caller.
        if int(getattr(settings, "hype_parallelism", 1)) > 1:
            return
        gap = float(settings.hype_llm_min_interval_seconds)
        if gap <= 0:
            return
        with HyPEGenerator._interval_lock:
            now = time.monotonic()
            wait = HyPEGenerator._next_llm_at - now
            if wait > 0:
                time.sleep(wait)
            HyPEGenerator._next_llm_at = time.monotonic() + gap

    @staticmethod
    def _prepare_chunk_text(raw: str) -> str:
        t = raw.strip()
        if not t:
            return ""
        limit = max(200, int(settings.hype_prompt_max_chunk_chars))
        if len(t) > limit:
            cut = t[:limit]
            t = cut.rsplit(" ", 1)[0] + " …" if " " in cut else cut + "…"
        return t

    @staticmethod
    def _chunk_too_noisy(text: str) -> bool:
        if len(text.strip()) < int(settings.hype_chunk_min_chars):
            return True
        sample = text[:3000]
        control = sum(1 for c in sample if ord(c) < 32 and c not in "\n\r\t")
        replacement = sample.count("\ufffd")
        xref_like = len(re.findall(r"\b\d{6,}\s+\d{5}\s+n\b", sample))
        if control > 6 or replacement > 3 or xref_like > 2:
            return True
        ref_hits = len(re.findall(r"\[\d+\]|arXiv:\d|10\.\d{4,}/", sample, re.I))
        if ref_hits >= 10 and ref_hits * 25 > len(sample):
            return True
        low = sample.lower()
        pseudo_hits = sum(
            1 for tok in ("←", "⇐", "procedure ", "end for", "end if", "require:", "ensure:", "algorithm ")
            if tok in low
        )
        if pseudo_hits >= 3:
            return True
        return False

    @staticmethod
    def _line_is_valid_question(line: str) -> bool:
        s = line.strip()
        if len(s) < 12:
            return False
        if re.match(r"^\s*\d+\s*[:.)-]", s):
            return False
        low = s.lower()
        if any(x in low for x in ("procedure ", "end for", "end if", "return e", "algorithm ")):
            return False
        if "←" in s or "⇐" in s or ":=" in s:
            return False
        letters = sum(1 for c in s if c.isalpha())
        if letters < 8:
            return False
        weird = sum(1 for c in s if not (c.isalnum() or c.isspace() or c in "?,'\"()-—–.:;/%"))
        if len(s) > 30 and weird / len(s) > 0.35:
            return False
        if s.count("=") > 3:
            return False
        return True

    def generate_for_chunk(self, chunk: Chunk) -> list[str]:
        base = self._prepare_chunk_text(chunk.text)
        if not base:
            return []
        if self._chunk_too_noisy(base):
            return []

        prompt_count = max(2, int(settings.hype_questions_per_chunk))
        prompt = (
            f"Generate exactly {prompt_count} diverse user questions that this context chunk can answer.\n"
            "Rules:\n"
            "1) Output one question per line.\n"
            "2) Do not include explanations.\n"
            "3) Keep questions grounded only in the chunk.\n"
            "4) Avoid near-duplicate paraphrases.\n"
            "5) Each line must be a single question ending with ?\n\n"
            f"Chunk:\n{base}"
        )
        self._throttle()
        generated = self._safe_generate(prompt)
        parsed = [q for q in self._extract_questions(generated) if self._line_is_valid_question(q)]
        if len(parsed) >= prompt_count:
            return parsed[:prompt_count]
        fallback = self._template_fallback(base, prompt_count)
        merged = self._dedupe(parsed + fallback)
        return self._ensure_count(merged, base, prompt_count)

    def _safe_generate(self, prompt: str) -> str:
        try:
            return self.llm.generate(prompt).strip()
        except Exception:
            return ""

    @staticmethod
    def _extract_questions(text: str) -> list[str]:
        out: list[str] = []
        for raw in (text or "").splitlines():
            line = re.sub(r"^\s*\d+[\).\-\:]\s*", "", raw).strip()
            if not line:
                continue
            if "?" not in line:
                line = f"{line}?"
            out.append(line)
        return HyPEGenerator._dedupe(out)

    @staticmethod
    def _template_fallback(base: str, count: int) -> list[str]:
        snippet = base[:120].strip()
        templates = [
            f"What does this passage explain about: {snippet}?",
            "What is the key idea in this passage?",
            "Which problem or claim does this passage address?",
            "What are the important details mentioned here?",
            "How would you summarize this chunk as a question?",
        ]
        if count <= len(templates):
            return templates[:count]
        extra = [f"What is another relevant question about this passage ({i + 1})?" for i in range(count - len(templates))]
        return templates + extra

    @staticmethod
    def _ensure_count(items: list[str], base: str, count: int) -> list[str]:
        if len(items) >= count:
            return items[:count]
        snippet = base[:80].strip() or "this passage"
        out = list(items)
        i = 1
        while len(out) < count:
            out.append(f"What additional insight does this passage provide about {snippet} ({i})?")
            i += 1
        return out[:count]

    @staticmethod
    def _dedupe(items: list[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for item in items:
            key = re.sub(r"\s+", " ", item.strip().lower())
            key = re.sub(r"[^\w\s?]", "", key, flags=re.UNICODE)
            if not key or key in seen:
                continue
            seen.add(key)
            out.append(item.strip())
        return out
