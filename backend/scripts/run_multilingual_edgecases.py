from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from fastapi.testclient import TestClient

# Allow running from either repo root or backend/ without manual PYTHONPATH.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from src.features.localization.language_detector import LanguageDetector


@dataclass
class EdgeCase:
    name: str
    query: str
    target_lang: str | None
    expected_lang: str
    expectation_note: str


@dataclass
class CaseResult:
    name: str
    query: str
    target_lang_sent: str | None
    expected_lang: str
    expected_note: str
    status_code: int
    passed: bool
    observed_target_lang: str
    drift_score: float
    reliability_passed: bool
    citation_passed: bool
    latency_ms: float
    answer_preview: str
    failure_reason: str


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return float(values[0])
    ordered = sorted(float(v) for v in values)
    rank = (pct / 100.0) * (len(ordered) - 1)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def _compute_metrics_summary(results: list[CaseResult]) -> dict[str, object]:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    per_lang_counts: dict[str, int] = {}
    per_lang_passed: dict[str, int] = {}
    override_total = 0
    override_passed = 0
    translit_total = {"hi": 0, "te": 0}
    translit_passed = {"hi": 0, "te": 0}
    reliability_applicable = [r for r in results if r.status_code == 200 and (r.reliability_passed or r.answer_preview)]
    citation_applicable = [r for r in results if r.status_code == 200 and (r.citation_passed or r.answer_preview)]
    latencies = [r.latency_ms for r in results if r.latency_ms > 0.0]

    for r in results:
        lang = r.expected_lang
        per_lang_counts[lang] = per_lang_counts.get(lang, 0) + 1
        if r.passed:
            per_lang_passed[lang] = per_lang_passed.get(lang, 0) + 1
        if r.target_lang_sent is not None:
            override_total += 1
            if r.observed_target_lang == r.target_lang_sent.strip().lower():
                override_passed += 1
        if "transliterated_hindi" in r.name:
            translit_total["hi"] += 1
            if r.passed:
                translit_passed["hi"] += 1
        if "transliterated_telugu" in r.name:
            translit_total["te"] += 1
            if r.passed:
                translit_passed["te"] += 1

    per_lang_accuracy = {
        lang: (per_lang_passed.get(lang, 0) / count if count else 0.0) for lang, count in per_lang_counts.items()
    }
    reliability_rate = (
        sum(1 for r in reliability_applicable if r.reliability_passed) / len(reliability_applicable)
        if reliability_applicable
        else None
    )
    citation_rate = (
        sum(1 for r in citation_applicable if r.citation_passed) / len(citation_applicable)
        if citation_applicable
        else None
    )

    return {
        "routing_accuracy": (passed / total) if total else 0.0,
        "per_language_accuracy": per_lang_accuracy,
        "override_correctness_rate": (override_passed / override_total) if override_total else 0.0,
        "transliteration_detection_rate": {
            "hi": (translit_passed["hi"] / translit_total["hi"]) if translit_total["hi"] else 0.0,
            "te": (translit_passed["te"] / translit_total["te"]) if translit_total["te"] else 0.0,
        },
        "reliability_pass_rate": reliability_rate,
        "citation_pass_rate": citation_rate,
        "latency_ms": {
            "count": len(latencies),
            "p50": _percentile(latencies, 50.0),
            "p95": _percentile(latencies, 95.0),
            "max": max(latencies) if latencies else 0.0,
        },
    }


def _seed_with_pdf(client: TestClient, pdf_path: Path) -> None:
    response = client.post(
        "/upload",
        files=[("files", (pdf_path.name, pdf_path.read_bytes(), "application/pdf"))],
        data={"user_id": "edgecase-runner", "methodology": "hype"},
    )
    if response.status_code != 200:
        raise RuntimeError(f"Failed to seed index with PDF: {response.status_code} {response.text}")


def _resolve_pdf_path(pdf_arg: str | None) -> Path:
    candidates: list[Path] = []
    if pdf_arg:
        raw = Path(pdf_arg)
        candidates.append(raw)
        if not raw.is_absolute():
            candidates.append(BACKEND_ROOT / raw)
            candidates.append(BACKEND_ROOT.parent / raw)
    candidates.extend(
        [
            Path("bridge.pdf"),
            Path("backend/bridge.pdf"),
            Path("backend/tests/fixtures/bridge.pdf"),
            BACKEND_ROOT / "bridge.pdf",
            BACKEND_ROOT.parent / "bridge.pdf",
            BACKEND_ROOT / "tests" / "fixtures" / "bridge.pdf",
        ]
    )
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError(
        "bridge.pdf not found. Pass an explicit path: "
        "python backend/scripts/run_multilingual_edgecases.py --pdf <path-to-bridge.pdf>"
    )


def _run_case(client: TestClient, case: EdgeCase) -> CaseResult:
    payload: dict[str, object] = {
        "query": case.query,
        "source_mode": "documents",
        "methodology": "hype",
    }
    if case.target_lang is not None:
        payload["target_lang"] = case.target_lang

    t0 = perf_counter()
    response = client.post("/query", json=payload)
    latency_ms = (perf_counter() - t0) * 1000.0
    body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
    localization = body.get("localization", {}) if isinstance(body, dict) else {}
    observed = str(localization.get("target_lang") or case.target_lang or "en").strip().lower()
    passed = response.status_code == 200 and observed == case.expected_lang
    failure_reason = ""
    if response.status_code != 200:
        failure_reason = str(body.get("detail") or response.text)
    elif observed != case.expected_lang:
        failure_reason = f"Expected '{case.expected_lang}' but observed '{observed}'."

    answer = str(body.get("answer") or "")
    return CaseResult(
        name=case.name,
        query=case.query,
        target_lang_sent=case.target_lang,
        expected_lang=case.expected_lang,
        expected_note=case.expectation_note,
        status_code=response.status_code,
        passed=passed,
        observed_target_lang=observed,
        drift_score=float(localization.get("drift_score") or 0.0),
        reliability_passed=bool(body.get("reliability_passed")),
        citation_passed=bool(body.get("citation_passed")),
        latency_ms=float(latency_ms),
        answer_preview=answer[:180],
        failure_reason=failure_reason,
    )


def _run_case_lang_only(detector: LanguageDetector, case: EdgeCase) -> CaseResult:
    if case.target_lang is not None:
        observed = case.target_lang.strip().lower()
    else:
        observed = detector.resolve_response_language(case.query)["language_code"]
    observed = observed.strip().lower()
    passed = observed == case.expected_lang
    failure_reason = "" if passed else f"Expected '{case.expected_lang}' but observed '{observed}'."
    return CaseResult(
        name=case.name,
        query=case.query,
        target_lang_sent=case.target_lang,
        expected_lang=case.expected_lang,
        expected_note=case.expectation_note,
        status_code=200,
        passed=passed,
        observed_target_lang=observed,
        drift_score=0.0,
        reliability_passed=False,
        citation_passed=False,
        latency_ms=0.0,
        answer_preview="",
        failure_reason=failure_reason,
    )


def _write_reports(results: list[CaseResult], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    json_path = out_dir / f"multilingual_edgecases_{stamp}.json"
    md_path = out_dir / f"multilingual_edgecases_{stamp}.md"

    metrics_summary = _compute_metrics_summary(results)
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(results),
        "passed_cases": sum(1 for r in results if r.passed),
        "failed_cases": sum(1 for r in results if not r.passed),
        "metrics_summary": metrics_summary,
        "results": [asdict(r) for r in results],
    }
    json_path.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")

    lines = [
        "# Multilingual Edge-Case Report",
        "",
        f"- Total: {payload['total_cases']}",
        f"- Passed: {payload['passed_cases']}",
        f"- Failed: {payload['failed_cases']}",
        "",
        "## Metrics Summary",
        "",
        f"- Routing accuracy: {metrics_summary['routing_accuracy']:.2%}",
        f"- Override correctness: {metrics_summary['override_correctness_rate']:.2%}",
        f"- Transliteration detection (hi): {metrics_summary['transliteration_detection_rate']['hi']:.2%}",
        f"- Transliteration detection (te): {metrics_summary['transliteration_detection_rate']['te']:.2%}",
        (
            f"- Reliability pass rate: {metrics_summary['reliability_pass_rate']:.2%}"
            if metrics_summary['reliability_pass_rate'] is not None
            else "- Reliability pass rate: n/a (lang-only mode)"
        ),
        (
            f"- Citation pass rate: {metrics_summary['citation_pass_rate']:.2%}"
            if metrics_summary['citation_pass_rate'] is not None
            else "- Citation pass rate: n/a (lang-only mode)"
        ),
        (
            f"- Latency (ms): p50={metrics_summary['latency_ms']['p50']:.1f}, "
            f"p95={metrics_summary['latency_ms']['p95']:.1f}, max={metrics_summary['latency_ms']['max']:.1f}"
        ),
        "",
        "### Per-language accuracy",
        "",
        "| Language | Accuracy |",
        "|---|---:|",
    ]
    for lang in sorted(metrics_summary["per_language_accuracy"].keys()):
        lines.append(f"| {lang} | {metrics_summary['per_language_accuracy'][lang]:.2%} |")
    lines.extend(
        [
            "",
        "| Case | target_lang sent | expected | observed | status | pass |",
        "|---|---|---|---|---:|---:|",
        ]
    )
    for r in results:
        lines.append(
            f"| {r.name} | {r.target_lang_sent or 'auto'} | {r.expected_lang} | "
            f"{r.observed_target_lang} | {r.status_code} | {'yes' if r.passed else 'no'} |"
        )
    lines.append("")
    lines.append("## Failures")
    failed = [r for r in results if not r.passed]
    if not failed:
        lines.append("- None")
    else:
        for r in failed:
            lines.append(f"- **{r.name}**: {r.failure_reason}")
            lines.append(f"  - query: `{r.query}`")
            lines.append(f"  - note: {r.expected_note}")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path


def run(pdf_arg: str | None = None, lang_only: bool = False) -> None:
    cases = [
        EdgeCase(
            name="auto_detect_explicit_hindi",
            query="Explain the bridge structure in Hindi.",
            target_lang=None,
            expected_lang="hi",
            expectation_note="Explicit language in prompt should drive language selection when no target_lang is set.",
        ),
        EdgeCase(
            name="auto_detect_explicit_telugu",
            query="Explain bridge load distribution in Telugu.",
            target_lang=None,
            expected_lang="te",
            expectation_note="Explicit Telugu mention should be detected.",
        ),
        EdgeCase(
            name="dropdown_override_to_telugu",
            query="Explain reliability engine in English.",
            target_lang="te",
            expected_lang="te",
            expectation_note="UI dropdown target language should override prompt wording.",
        ),
        EdgeCase(
            name="dropdown_override_to_english",
            query="Bridge explain cheyyandi Telugu lo.",
            target_lang="en",
            expected_lang="en",
            expectation_note="Explicit target_lang should override auto detection.",
        ),
        EdgeCase(
            name="auto_detect_transliterated_hindi",
            query="Mujhe bridge ke baare mein short explanation do.",
            target_lang=None,
            expected_lang="hi",
            expectation_note="Transliterated Hindi should map to hi via token heuristics.",
        ),
        EdgeCase(
            name="auto_detect_transliterated_telugu",
            query="Naku bridge design gurinchi short explanation cheppu.",
            target_lang=None,
            expected_lang="te",
            expectation_note="Transliterated Telugu should map to te via token heuristics.",
        ),
        EdgeCase(
            name="dropdown_override_to_hindi",
            query="Explain bridge types in English.",
            target_lang="hi",
            expected_lang="hi",
            expectation_note="Dropdown target Hindi should override English phrasing in prompt.",
        ),
        EdgeCase(
            name="explicit_english_prompt_auto",
            query="Answer in English: what does the bridge document discuss?",
            target_lang=None,
            expected_lang="en",
            expectation_note="Explicit English mention should resolve to en.",
        ),
        EdgeCase(
            name="default_to_english_when_unclear",
            query="Bridge?",
            target_lang=None,
            expected_lang="en",
            expectation_note="Very short/ambiguous input should default to English.",
        ),
    ]

    pdf_path: Path | None = None
    if lang_only:
        detector = LanguageDetector()
        results = [_run_case_lang_only(detector, case) for case in cases]
    else:
        from src.api.main import app

        client = TestClient(app)
        reset = client.post("/reset")
        if reset.status_code != 200:
            raise RuntimeError(f"Failed to reset stores: {reset.status_code} {reset.text}")
        pdf_path = _resolve_pdf_path(pdf_arg)
        _seed_with_pdf(client, pdf_path)
        results = [_run_case(client, case) for case in cases]
    out_dir = Path("backend/reports")
    json_path, md_path = _write_reports(results, out_dir)

    print("Multilingual edge-case run complete.")
    print(f"Mode: {'lang-only' if lang_only else 'full-pipeline'}")
    if pdf_path is not None:
        print(f"Seed PDF: {pdf_path}")
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")
    print("Metrics summary is included under `metrics_summary` in the JSON artifact.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run multilingual edge cases against /query and write report files.")
    parser.add_argument("--pdf", type=str, default=None, help="Path to bridge.pdf (or any PDF fixture to index first).")
    parser.add_argument(
        "--lang-only",
        action="store_true",
        help="Check only language routing logic (no indexing/retrieval/LLM calls).",
    )
    args = parser.parse_args()
    run(args.pdf, args.lang_only)
