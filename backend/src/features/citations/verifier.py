from __future__ import annotations

from dataclasses import dataclass
import re

from src.core.contracts import Chunk
from src.core.settings import settings


@dataclass(frozen=True)
class CitationVerificationResult:
    passed: bool
    faithfulness_score: float
    unsupported_claims: list[str]
    reason: str


class CitationVerifier:
    STOPWORDS = {"the", "is", "a", "an", "of", "to", "and", "in", "for", "with", "according", "provided", "context"}

    def verify(self, answer: str, cited_chunks: list[Chunk]) -> CitationVerificationResult:
        claims = self._claims(answer)
        corpus_chunks = [self._tokens(c.text) for c in cited_chunks]
        non_latin_answer = self._is_predominantly_non_latin(answer)
        min_overlap = 0.22 if non_latin_answer else 0.35
        unsupported: list[str] = []
        for claim in claims:
            claim_terms = self._tokens(claim)
            if not claim_terms:
                continue
            best_overlap = 0.0
            for chunk_terms in corpus_chunks:
                overlap = len(claim_terms & chunk_terms) / max(len(claim_terms), 1)
                best_overlap = max(best_overlap, overlap)
            if best_overlap < min_overlap:
                unsupported.append(claim)
        score = 1.0 if not claims else 1 - (len(unsupported) / len(claims))
        # Unicode-heavy languages can be semantically faithful with lower token overlap.
        threshold = min(settings.citation_faithfulness_threshold, 0.55) if non_latin_answer else settings.citation_faithfulness_threshold
        passed = score >= threshold
        return CitationVerificationResult(
            passed=passed,
            faithfulness_score=score,
            unsupported_claims=unsupported,
            reason="ok" if passed else "insufficient_chunk_support",
        )

    @classmethod
    def _tokens(cls, text: str) -> set[str]:
        # Unicode-aware tokenization so non-Latin scripts (Hindi/Telugu/etc.) are scored fairly.
        tokens = {t for t in re.findall(r"\w+", text.lower(), flags=re.UNICODE) if t and t not in cls.STOPWORDS}
        return tokens

    @staticmethod
    def _claims(answer: str) -> list[str]:
        # Split on common sentence delimiters across scripts.
        parts = re.split(r"[.\n?!।॥]+", answer or "")
        return [p.strip() for p in parts if p and p.strip()]

    @staticmethod
    def _is_predominantly_non_latin(text: str) -> bool:
        letters = [c for c in (text or "") if c.isalpha()]
        if not letters:
            return False
        latin = sum(1 for c in letters if ("a" <= c.lower() <= "z"))
        return (latin / max(len(letters), 1)) < 0.5

    @staticmethod
    def restitch_supported_only(answer: str, unsupported_claims: list[str]) -> str:
        claims = [line.strip() for line in answer.split(".") if line.strip()]
        supported = [c for c in claims if c not in set(unsupported_claims)]
        if not supported:
            return "Insufficient support in retrieved citations."
        return ". ".join(supported).strip() + "."

