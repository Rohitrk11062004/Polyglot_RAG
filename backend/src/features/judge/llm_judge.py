from __future__ import annotations

import json
import re
from typing import Any

from src.features.generation.llm_client import LLMClient


class LLMJudge:
    """Single-pass answer judge returning normalized quality dimensions."""

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm_client = llm_client

    def evaluate(self, *, query: str, answer: str, context_preview: str) -> dict[str, Any]:
        prompt = (
            "You are a strict RAG answer judge.\n"
            "Return JSON only with schema:\n"
            "{"
            '"retrieval":{"relevance":0..1,"coverage":0..1,"noise":0..1},'
            '"generation":{"faithfulness":0..1,"completeness":0..1,"language_adherence":0..1},'
            '"overall_score":0..1,'
            '"verdict":"pass|caution|fail",'
            '"notes":"short note"'
            "}\n"
            "Scoring guidance:\n"
            "- relevance: context relevance to question\n"
            "- coverage: whether answer uses enough context\n"
            "- noise: 1 means low noise\n"
            "- faithfulness: factual grounding in context\n"
            "- completeness: response completeness\n"
            "- language_adherence: follows requested language\n\n"
            f"Question:\n{query}\n\n"
            f"Answer:\n{answer}\n\n"
            f"Context preview:\n{context_preview[:3000]}"
        )
        raw = self.llm_client.generate(prompt)
        parsed = self._safe_parse(raw)
        return self._normalize(parsed)

    @staticmethod
    def _safe_parse(raw: str) -> dict[str, Any]:
        try:
            return json.loads(raw)
        except Exception:
            m = re.search(r"\{[\s\S]*\}", raw or "")
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    pass
        return {}

    @staticmethod
    def _clamp(x: Any, default: float = 0.5) -> float:
        try:
            return max(0.0, min(1.0, float(x)))
        except Exception:
            return default

    def _normalize(self, data: dict[str, Any]) -> dict[str, Any]:
        retrieval = data.get("retrieval", {}) if isinstance(data.get("retrieval"), dict) else {}
        generation = data.get("generation", {}) if isinstance(data.get("generation"), dict) else {}
        out = {
            "retrieval": {
                "relevance": self._clamp(retrieval.get("relevance")),
                "coverage": self._clamp(retrieval.get("coverage")),
                "noise": self._clamp(retrieval.get("noise")),
            },
            "generation": {
                "faithfulness": self._clamp(generation.get("faithfulness")),
                "completeness": self._clamp(generation.get("completeness")),
                "language_adherence": self._clamp(generation.get("language_adherence")),
            },
            "overall_score": self._clamp(data.get("overall_score")),
            "verdict": str(data.get("verdict") or "caution").lower(),
            "notes": str(data.get("notes") or ""),
        }
        if out["verdict"] not in {"pass", "caution", "fail"}:
            out["verdict"] = "caution"
        return out

