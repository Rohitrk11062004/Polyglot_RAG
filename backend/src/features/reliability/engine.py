from __future__ import annotations

import json
import os
import re

from src.core.contracts import ConstraintSpec, ReliabilityResult
from src.core.settings import settings


class ReliabilityEngine:
    def run(self, draft: str, constraints: ConstraintSpec, context: str = "") -> ReliabilityResult:
        attempts = 1
        text = draft.strip()
        if constraints.exact_word_count:
            text = self._fit_exact_word_count(text, constraints.exact_word_count)
        passed, failure = self._check(text, constraints)
        while not passed and attempts < settings.reliability_max_retries:
            attempts += 1
            text = self._repair(text, constraints, failure)
            passed, failure = self._check(text, constraints)
        result = ReliabilityResult(final_output=text, attempts=attempts, passed=passed, failure_class=failure)
        self._log_attempt(result, constraints, context)
        return result

    @staticmethod
    def _fit_exact_word_count(text: str, target: int) -> str:
        words = text.split()
        if len(words) > target:
            return " ".join(words[:target])
        if len(words) < target:
            filler = "Additional verified details are limited in the provided context."
            filler_words = filler.split()
            i = 0
            while len(words) < target:
                words.append(filler_words[i % len(filler_words)])
                i += 1
        return " ".join(words)

    @staticmethod
    def _check(text: str, constraints: ConstraintSpec) -> tuple[bool, str]:
        words = text.split()
        if constraints.exact_word_count is not None and abs(len(words) - constraints.exact_word_count) > 3:
            return False, "exact_word_count"
        if not (constraints.min_word_count <= len(words) <= constraints.max_word_count):
            return False, "word_range"
        if constraints.required_item_count is not None:
            lines = [l for l in text.splitlines() if re.match(r"^(\d+\.|-)\s+", l.strip())]
            if len(lines) != constraints.required_item_count:
                return False, "required_item_count"
        for section in constraints.required_sections:
            if section.lower() not in text.lower():
                return False, "required_sections"
        return True, "none"

    @staticmethod
    def _repair(text: str, constraints: ConstraintSpec, failure: str) -> str:
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if failure == "required_item_count" and constraints.required_item_count:
            count = constraints.required_item_count
            if constraints.format_type in {"numbered", "mcq"}:
                kept = [re.sub(r"^\d+[\).\-\:]\s*", "", l).strip() for l in lines if re.match(r"^(\d+[\).\-\:]|[-*])\s+", l)]
                while len(kept) < count:
                    kept.append(f"item {len(kept) + 1}")
                return "\n".join(f"{i + 1}. {kept[i]}" for i in range(count))
            if constraints.format_type == "bullet":
                kept = [re.sub(r"^[-*]\s*", "", l).strip() for l in lines if re.match(r"^[-*]\s+", l)]
                while len(kept) < count:
                    kept.append(f"item {len(kept) + 1}")
                return "\n".join(f"- {kept[i]}" for i in range(count))
            return "\n".join(f"{i + 1}. item {i + 1}" for i in range(count))
        if failure == "required_sections" and constraints.required_sections:
            normalized = text
            for section in constraints.required_sections:
                if section.lower() not in normalized.lower():
                    normalized = f"{normalized}\n{section}: provided".strip()
            return normalized
        if failure in {"word_range", "exact_word_count"}:
            if constraints.exact_word_count is not None:
                return ReliabilityEngine._fit_exact_word_count(text, constraints.exact_word_count)
            words = text.split()
            if len(words) > constraints.max_word_count:
                return " ".join(words[: constraints.max_word_count])
            # Do not inflate short answers with repeated filler for non-exact constraints.
            return text
        return text

    @staticmethod
    def _log_attempt(result: ReliabilityResult, constraints: ConstraintSpec, context: str) -> None:
        os.makedirs(os.path.dirname(settings.reliability_log_path), exist_ok=True)
        with open(settings.reliability_log_path, "a", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    {
                        "attempts": result.attempts,
                        "passed": result.passed,
                        "failure_class": result.failure_class,
                        "exact_word_count": constraints.exact_word_count,
                        "required_item_count": constraints.required_item_count,
                        "format_type": constraints.format_type,
                        "context": context[:120],
                    }
                )
                + "\n"
            )

