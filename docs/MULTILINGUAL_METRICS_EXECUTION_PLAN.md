# Multilingual Metrics Execution Plan

## Goal
Create a repeatable evaluation flow for multilingual behavior (Hindi, Telugu, English) and report both language-routing correctness and answer quality indicators.

## Current Status
- The runner now emits aggregated metrics in JSON under `metrics_summary`.
- Markdown report now includes a metrics summary block and per-language accuracy table.
- Supported metrics currently produced:
  - routing accuracy
  - per-language accuracy (`hi`, `te`, `en`)
  - override correctness rate
  - transliteration detection rate (`hi`, `te`)
  - reliability pass rate (full-pipeline mode)
  - citation pass rate (full-pipeline mode)
  - latency summary (`p50`, `p95`, `max`)

## Scope (Phase 1)
- Reuse `bridge.pdf` as the controlled corpus fixture.
- Use `backend/scripts/run_multilingual_edgecases.py` as the execution entrypoint.
- Keep focus on language-routing edge cases first (explicit language, dropdown override, transliteration, default fallback).

## Metrics To Produce
- Language routing accuracy: `passed_cases / total_cases`.
- Per-language accuracy: `hi`, `te`, `en`.
- Override correctness rate (`target_lang` provided vs observed target).
- Transliteration detection rate (Hindi and Telugu tracked separately).
- Reliability pass rate.
- Citation pass rate.
- Basic latency summary (if available in responses): p50, p95, max.

## Output Artifacts
- JSON run artifact with raw case-level fields.
- Markdown run summary with pass/fail table and failure notes.
- Aggregated metrics block in JSON (`metrics_summary`) for dashboards.

## Execution Steps
1. Run the fast language-routing suite (no model/network dependency):
   - `python backend/scripts/run_multilingual_edgecases.py --lang-only`
2. Run the full pipeline with `bridge.pdf` seeded:
   - `python backend/scripts/run_multilingual_edgecases.py --pdf bridge.pdf`
3. Open the latest report pair from `backend/reports/`:
   - `multilingual_edgecases_<timestamp>.json`
   - `multilingual_edgecases_<timestamp>.md`
4. Verify `metrics_summary` in JSON and the metrics section in Markdown.
5. Compare latest run against prior run for regression checks.

## Examiner Demo Pack (What to show)
- Input fixture: `bridge.pdf`
- Run command(s): `--lang-only` first, then full-pipeline
- Metrics to present:
  - routing accuracy (overall and per-language)
  - transliteration detection rates (Hindi/Telugu)
  - override correctness rate
  - reliability/citation pass rates
  - latency p50/p95/max
- Evidence files:
  - timestamped JSON artifact
  - timestamped Markdown summary
  - one failure case before/after fix (if applicable)

## Suggested Acceptance Targets (Phase 1)
- Routing accuracy: `>= 90%`
- Per-language accuracy:
  - `hi >= 90%`
  - `te >= 90%`
  - `en >= 95%`
- Override correctness rate: `100%`
- Transliteration detection:
  - `hi >= 90%`
  - `te >= 90%`
- Reliability pass rate (full mode): `>= 85%` (raise after stabilization)
- Citation pass rate (full mode): `>= 85%` (raise after stabilization)

## Known Current Failure
- Case: `auto_detect_transliterated_telugu`
- Query: `Naku bridge design gurinchi short explanation cheppu.`
- Expected: `te`
- Observed: `en`

## Why This Fails
- Telugu transliteration detection is token-based.
- Current Telugu token lexicon in `backend/src/features/localization/language_detector.py` is limited and does not include key tokens used in the failing query (`naku`, `gurinchi`, `cheppu`).
- The detector therefore falls through to generic language detection, which resolves to `en`.

## Fix Plan (Next)
- Expand `_roman_telugu_tokens` with high-frequency transliterated Telugu markers (`naku`, `naaku`, `gurinchi`, `cheppu`, `cheppandi`, etc.).
- Add targeted unit tests for Telugu transliteration variants.
- Re-run multilingual edge suite and verify `auto_detect_transliterated_telugu` passes.

## Notes
- In `--lang-only` mode, reliability/citation/latency-from-LLM are not applicable and should be interpreted accordingly.
- Full-pipeline runs require working provider/network setup; if unavailable, use language-only outputs for routing-only validation and clearly label the scope.

## Optional Extensions (Phase 2)
- Add script-compliance metrics (Devanagari ratio for Hindi, Telugu script ratio for Telugu).
- Add confusion matrix (`expected_lang x observed_lang`).
- Add multi-run stability metrics (flake rate across repeated runs).
