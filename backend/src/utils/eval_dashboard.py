from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from src.core.settings import settings


class EvalDashboard:
    def __init__(self, log_path: str | None = None) -> None:
        self.log_path = Path(log_path or settings.eval_log_path)

    def read_logs(self) -> list[dict[str, Any]]:
        if not self.log_path.exists():
            return []
        out: list[dict[str, Any]] = []
        with open(self.log_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except Exception:
                    continue
        return out

    def summary(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        if not records:
            return {
                "total_queries": 0,
                "avg_confidence": 0.0,
                "refusal_rate": 0.0,
                "avg_judge_score": 0.0,
                "avg_faithfulness": 0.0,
                "avg_usefulness": 0.0,
                "avg_grounding_score": 0.0,
                "languages": {},
                "intents": {},
                "judge_verdict_dist": {},
                "avg_confidence_by_intent": {},
                "failed_queries": [],
            }

        total = len(records)
        confidences = [float(r.get("confidence", 0.5)) for r in records]
        refusals = sum(1 for r in records if bool(r.get("refused", False)))
        judge_scores = [float(r.get("judge", {}).get("overall_score", 0.5)) for r in records]
        faiths = [float(r.get("self_rag", {}).get("faithfulness", 0.5)) for r in records]
        usefuls = [float(r.get("self_rag", {}).get("usefulness", 0.5)) for r in records]
        grounding = [float(r.get("grounding", {}).get("support_ratio", 0.5)) for r in records]
        languages = Counter(str(r.get("response_language", "unknown")) for r in records)
        intents = Counter(str(r.get("intent", "qa")) for r in records)
        verdicts = Counter(str(r.get("judge", {}).get("verdict", "caution")) for r in records)

        by_intent: dict[str, list[float]] = defaultdict(list)
        for r in records:
            by_intent[str(r.get("intent", "qa"))].append(float(r.get("confidence", 0.5)))
        avg_by_intent = {k: (sum(v) / len(v) if v else 0.0) for k, v in by_intent.items()}

        failed = sorted(
            [
                {
                    "query": str(r.get("query", ""))[:180],
                    "confidence": float(r.get("confidence", 0.5)),
                    "refused": bool(r.get("refused", False)),
                    "refusal_reason": str(r.get("refusal_reason", "")),
                    "judge_verdict": str(r.get("judge", {}).get("verdict", "caution")),
                }
                for r in records
                if bool(r.get("refused", False)) or float(r.get("confidence", 0.5)) < 0.5
            ],
            key=lambda x: x["confidence"],
        )[:10]

        return {
            "total_queries": total,
            "avg_confidence": sum(confidences) / total,
            "refusal_rate": refusals / total,
            "avg_judge_score": sum(judge_scores) / total,
            "avg_faithfulness": sum(faiths) / total,
            "avg_usefulness": sum(usefuls) / total,
            "avg_grounding_score": sum(grounding) / total,
            "languages": dict(languages),
            "intents": dict(intents),
            "judge_verdict_dist": dict(verdicts),
            "avg_confidence_by_intent": avg_by_intent,
            "failed_queries": failed,
        }

