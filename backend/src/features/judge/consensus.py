from __future__ import annotations

from typing import Any

from src.core.settings import settings
from src.features.generation.llm_client import LLMClient
from src.features.judge.llm_judge import LLMJudge


class JudgeConsensus:
    """Run one or more judges (optionally cross-provider) and aggregate."""

    def __init__(self, provider_hint: str | None = None) -> None:
        self.provider_hint = (provider_hint or settings.llm_provider).lower()

    def evaluate(self, *, query: str, answer: str, context_preview: str) -> dict[str, Any]:
        providers = self._provider_plan()
        runs: list[dict[str, Any]] = []
        for provider in providers:
            try:
                client = LLMClient(provider_override=provider)
                runs.append(LLMJudge(client).evaluate(query=query, answer=answer, context_preview=context_preview))
            except Exception:
                continue

        if not runs:
            runs = [self._default_run()]

        scores = [float(r.get("overall_score", 0.5)) for r in runs]
        avg_score = sum(scores) / len(scores)
        disagreement = (max(scores) - min(scores)) if len(scores) > 1 else 0.0
        verdict = "pass" if avg_score >= 0.7 else ("caution" if avg_score >= 0.5 else "fail")
        if disagreement > float(settings.judge_max_disagreement):
            verdict = "caution"

        primary = dict(runs[0])
        primary["overall_score"] = max(0.0, min(1.0, avg_score))
        primary["verdict"] = verdict
        primary["consensus_meta"] = {
            "judges": len(runs),
            "providers": providers[: len(runs)],
            "scores": scores,
            "disagreement": disagreement,
        }
        return primary

    def _provider_plan(self) -> list[str]:
        if not settings.enable_judge_consensus:
            return [self.provider_hint]
        count = max(1, int(settings.judge_consensus_count))
        if count == 1:
            return [self.provider_hint]
        # Cross-provider consensus when possible.
        ordered = [self.provider_hint]
        alt = "openrouter" if self.provider_hint == "groq" else "groq"
        ordered.append(alt)
        return ordered[:count]

    @staticmethod
    def _default_run() -> dict[str, Any]:
        return {
            "retrieval": {"relevance": 0.5, "coverage": 0.5, "noise": 0.5},
            "generation": {"faithfulness": 0.5, "completeness": 0.5, "language_adherence": 0.5},
            "overall_score": 0.5,
            "verdict": "caution",
            "notes": "judge_unavailable",
        }

