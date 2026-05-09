from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

from fastapi.testclient import TestClient

from src.api.main import app


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = int(0.95 * (len(ordered) - 1))
    return ordered[idx]


def run() -> None:
    client = TestClient(app)
    fixture = Path("backend/tests/fixtures/bridge.pdf")
    if not fixture.exists():
        raise FileNotFoundError(f"Missing fixture: {fixture}")

    reset = client.post("/reset")
    if reset.status_code != 200:
        raise RuntimeError(f"reset failed: {reset.text}")

    upload = client.post(
        "/upload",
        files=[("files", ("bridge.pdf", fixture.read_bytes()))],
        data={"user_id": "method-bench"},
    )
    if upload.status_code != 200:
        raise RuntimeError(f"upload failed: {upload.text}")

    queries = [
        "What is a truss bridge?",
        "Explain how truss design distributes load.",
        "What is a suspension bridge?",
        "How does a truss handle forces?",
    ]
    methods = ["baseline", "hyde", "hype"]
    source_modes = ["documents", "both"]
    runs_per_combo = 12

    rows: list[dict] = []
    for source_mode in source_modes:
        for method in methods:
            wall_samples: list[float] = []
            api_samples: list[float] = []
            citation_ok = 0
            reliability_ok = 0
            no_info_count = 0
            source_counts: list[int] = []

            for i in range(runs_per_combo):
                q = queries[i % len(queries)]
                t0 = time.perf_counter()
                response = client.post(
                    "/query",
                    json={
                        "query": q,
                        "source_mode": source_mode,
                        "target_lang": "en",
                        "methodology": method,
                    },
                )
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if response.status_code != 200:
                    continue
                body = response.json()
                wall_samples.append(elapsed_ms)
                api_samples.append(float(body.get("latency_ms") or 0.0))
                citation_ok += int(bool(body.get("citation_passed")))
                reliability_ok += int(bool(body.get("reliability_passed")))
                no_info_count += int(bool(body.get("no_info")))
                source_counts.append(len(body.get("sources") or []))

            if not wall_samples:
                continue
            n = len(wall_samples)
            rows.append(
                {
                    "source_mode": source_mode,
                    "methodology": method,
                    "runs": n,
                    "wall_p50_ms": round(statistics.median(wall_samples), 2),
                    "wall_p95_ms": round(_p95(wall_samples), 2),
                    "api_p50_ms": round(statistics.median(api_samples), 2),
                    "api_p95_ms": round(_p95(api_samples), 2),
                    "citation_pass_rate": round(citation_ok / n, 3),
                    "reliability_pass_rate": round(reliability_ok / n, 3),
                    "no_info_rate": round(no_info_count / n, 3),
                    "avg_sources": round(sum(source_counts) / max(n, 1), 2),
                }
            )

    rows = sorted(rows, key=lambda r: (r["source_mode"], r["methodology"]))
    print("=== Methodology Benchmark ===")
    for row in rows:
        print(json.dumps(row, ensure_ascii=True))

    metrics = client.get("/metrics").json()
    print("=== Metrics Snapshot (/metrics) ===")
    print(json.dumps(metrics, ensure_ascii=True))


if __name__ == "__main__":
    run()
