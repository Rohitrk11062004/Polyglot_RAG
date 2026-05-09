from __future__ import annotations

import json
from dataclasses import dataclass, field
from math import ceil
from pathlib import Path
from statistics import median

from src.core.settings import settings


@dataclass
class MetricsStore:
    query_count: int = 0
    no_info_count: int = 0
    reliability_pass_count: int = 0
    citation_pass_count: int = 0
    drift_scores: list[float] = field(default_factory=list)
    latencies_ms: list[float] = field(default_factory=list)
    query_failed_count: int = 0
    citation_fallback_count: int = 0
    localization_retry_count: int = 0
    worker_job_success_count: int = 0
    worker_job_failed_count: int = 0
    by_methodology: dict[str, dict] = field(default_factory=dict)
    retrieval_latencies_ms: list[float] = field(default_factory=list)
    indexing_count: int = 0
    indexing_latencies_ms: list[float] = field(default_factory=list)

    def _persist_snapshot(self) -> None:
        try:
            target = Path(settings.metrics_json_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("w", encoding="utf-8") as handle:
                json.dump(self.snapshot(), handle, ensure_ascii=True, indent=2)
        except Exception:
            # Metrics persistence is best-effort and should never break requests.
            return

    def record(
        self,
        *,
        no_info: bool,
        reliability_passed: bool,
        citation_passed: bool,
        drift_score: float,
        latency_ms: float,
        localization_retries: int = 0,
        used_citation_fallback: bool = False,
        methodology: str = "hype",
        retrieval_latency_ms: float | None = None,
    ) -> None:
        method = (methodology or "hype").strip().lower()
        self.query_count += 1
        self.no_info_count += int(no_info)
        self.reliability_pass_count += int(reliability_passed)
        self.citation_pass_count += int(citation_passed)
        self.drift_scores.append(drift_score)
        self.latencies_ms.append(latency_ms)
        self.localization_retry_count += localization_retries
        self.citation_fallback_count += int(used_citation_fallback)
        if retrieval_latency_ms is not None:
            self.retrieval_latencies_ms.append(retrieval_latency_ms)
        bucket = self.by_methodology.setdefault(
            method,
            {
                "query_count": 0,
                "no_info_count": 0,
                "reliability_pass_count": 0,
                "citation_pass_count": 0,
                "latencies_ms": [],
                "query_failed_count": 0,
            },
        )
        bucket["query_count"] += 1
        bucket["no_info_count"] += int(no_info)
        bucket["reliability_pass_count"] += int(reliability_passed)
        bucket["citation_pass_count"] += int(citation_passed)
        bucket["latencies_ms"].append(latency_ms)
        self._persist_snapshot()

    def record_query_failure(self) -> None:
        self.query_failed_count += 1
        self._persist_snapshot()

    def record_worker_job(self, *, success: bool) -> None:
        if success:
            self.worker_job_success_count += 1
        else:
            self.worker_job_failed_count += 1
        self._persist_snapshot()

    def record_indexing(self, *, latency_ms: float) -> None:
        self.indexing_count += 1
        self.indexing_latencies_ms.append(latency_ms)
        self._persist_snapshot()

    def snapshot(self) -> dict:
        def pct(values: list[float], p: float) -> float:
            if not values:
                return 0.0
            ordered = sorted(values)
            if len(ordered) == 1:
                return ordered[0]
            # Use nearest-rank percentile to avoid p95 falling below p50
            # for small sample sizes.
            rank = ceil((p / 100.0) * len(ordered))
            idx = min(max(rank - 1, 0), len(ordered) - 1)
            return ordered[idx]

        per_method: dict[str, dict] = {}
        for name, b in self.by_methodology.items():
            q = int(b["query_count"])
            lats = list(b["latencies_ms"])
            per_method[name] = {
                "query_count": q,
                "no_info_rate": (b["no_info_count"] / q) if q else 0.0,
                "reliability_pass_rate": (b["reliability_pass_count"] / q) if q else 0.0,
                "citation_pass_rate": (b["citation_pass_count"] / q) if q else 0.0,
                "latency_p50_ms": median(lats) if lats else 0.0,
                "latency_p95_ms": pct(lats, 95),
                "query_failed_count": int(b.get("query_failed_count", 0)),
            }
        return {
            "query_count": self.query_count,
            "no_info_rate": (self.no_info_count / self.query_count) if self.query_count else 0.0,
            "reliability_pass_rate": (self.reliability_pass_count / self.query_count) if self.query_count else 0.0,
            "citation_pass_rate": (self.citation_pass_count / self.query_count) if self.query_count else 0.0,
            "avg_drift_score": (sum(self.drift_scores) / len(self.drift_scores)) if self.drift_scores else 0.0,
            "latency_p50_ms": median(self.latencies_ms) if self.latencies_ms else 0.0,
            "latency_p95_ms": pct(self.latencies_ms, 95),
            "retrieval_latency_p50_ms": median(self.retrieval_latencies_ms) if self.retrieval_latencies_ms else 0.0,
            "retrieval_latency_p95_ms": pct(self.retrieval_latencies_ms, 95),
            "indexing_count": self.indexing_count,
            "indexing_latency_p50_ms": median(self.indexing_latencies_ms) if self.indexing_latencies_ms else 0.0,
            "indexing_latency_p95_ms": pct(self.indexing_latencies_ms, 95),
            "query_failed_count": self.query_failed_count,
            "citation_fallback_count": self.citation_fallback_count,
            "localization_retry_count": self.localization_retry_count,
            "worker_job_success_count": self.worker_job_success_count,
            "worker_job_failed_count": self.worker_job_failed_count,
            "by_methodology": per_method,
        }

    def reset(self) -> None:
        self.query_count = 0
        self.no_info_count = 0
        self.reliability_pass_count = 0
        self.citation_pass_count = 0
        self.drift_scores = []
        self.latencies_ms = []
        self.query_failed_count = 0
        self.citation_fallback_count = 0
        self.localization_retry_count = 0
        self.worker_job_success_count = 0
        self.worker_job_failed_count = 0
        self.by_methodology = {}
        self.retrieval_latencies_ms = []
        self.indexing_count = 0
        self.indexing_latencies_ms = []
        self._persist_snapshot()


metrics_store = MetricsStore()

