# HyPE - TODO Tomorrow

Focus for tomorrow: finish Upload + Ask validation across file types, then push Web RAG to production-ready behavior.

## 0) Quick start checks

- [ ] Start backend and frontend (`uvicorn` + `npm run dev`).
- [ ] Confirm no stale HyPE preview appears before a fresh upload.
- [x] Clear old runtime artifacts if needed (`/reset`, fresh browser tab).

## 1) Upload + Ask - file format validation

For each format, verify: upload success, chunk count > 0, HyPE questions generated, Ask answer returned with citations, and HyPE preview panel shows current-session data only.

- [x] `PDF` (`bridge.pdf` + one short PDF)
- [x] `DOCX`
- [x] `PPTX`
- [x] `XLSX`
- [x] `CSV`
- [x] `TXT` / `MD`
- [x] `HTML`
- [x] `JSON`
- [x] `PNG` / `JPG` (OCR path)
- [x] `Audio/Video` (if enabled in this env)

### 1.1) Failure path checks

- [x] Empty file / near-empty text file
- [x] Corrupted binary masquerading as text
- [x] Very large file upload stress test
- [x] Mixed-language document (EN + HI/ES) behavior sanity

## 2) HyPE indexing quality checks

- [ ] Confirm no noisy pseudo-code style generated questions in preview.
- [ ] Spot-check that references/bibliography chunks are skipped or produce safe fallback questions.
- [x] Watch logs for Groq/OpenRouter `429` frequency after throttling changes.
- [ ] Confirm per-chunk generated question count matches `hype_questions_per_chunk`.

## 3) Web RAG implementation and validation

- [x] Validate source mode routing in UI (`documents | web | both`). (API path validated)
- [x] Verify `web_loader.load()` tuple contract `(chunks, no_info)` in live path.
- [x] Confirm hard refusal when `no_info=True` in web mode.
- [x] Check DOM-density + boilerplate filtering are active.
- [ ] Validate token budget cap behavior for web sources.
- [ ] Validate `both` mode fusion balance and result diversity.

## 4) Logging, metrics, and stability

- [x] Confirm `http.jsonl` no longer stores raw multipart binary payload previews.
- [x] Confirm `llm.jsonl` captures retries/errors cleanly for debugging.
- [x] Check `/metrics` values for query failures, localization retries, citation fallback counts.
- [x] Capture rough latency notes (p50/p95) for upload + ask + web query.

## 5) End-of-day acceptance checklist

- [x] Upload + Ask works on at least 8/10 file format categories above.
- [ ] Web mode returns grounded answers with citations on at least 5 sample queries.
- [x] At least 1 no-info case returns hard refusal (not blank answer).
- [ ] No stale HyPE preview data appears across page reloads before new upload.
- [x] No critical errors in backend console during full smoke run.

## 6) Nice-to-have (only if time remains)

- [ ] Add explicit frontend message when HyPE preview is cleared for a new indexing run.
- [ ] Add tiny upload summary badge (files, chunks, generated questions) beside preview.
- [ ] Draft README section: "Supported file types and known limitations".

## Notes from current run

- `DOCX`/`PPTX`/`XLSX` ingestion was fixed in backend structured byte parsing and validated with tests/smoke uploads.
- Web provider keys are not configured in this environment (`serper` + `bing` unavailable), so web mode currently returns `no_info=True` by design.
- `hype_questions_per_chunk` strict count remains open because provider-fallback output does not reliably return exactly 5 parseable questions when API keys are absent.

