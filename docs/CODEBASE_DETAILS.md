# Codebase Details

This document explains the current HyPE codebase structure, execution paths, and major subsystems in implementation-oriented detail.

## Repository Layout

- `backend/` - API-first backend, retrieval/generation logic, tests, scripts, runtime artifacts
- `frontend/` - React/Vite UI workbench for upload/query flows
- `docs/` - consolidated markdown documentation
- `bridge.pdf` - commonly used local fixture for smoke/edge validation

## Backend (`backend/src`)

### API Layer

- `api/main.py` wires routers and middleware.
- Primary routes include:
  - `/query` for unified query flow (`documents`, `web`, `both`)
  - `/query/stream` for SSE token streaming + final payload event
  - `/index` for text indexing
  - `/upload` + `/ask` compatibility endpoints
  - `/metrics`, `/health`, `/ops/index/integrity`
  - worker routes for long-running indexing jobs
    - `POST /workers/index`
    - `GET /workers/index/{job_id}`
    - `POST /workers/upload` (workerized upload indexing)

### Core Contracts and Settings

- `core/contracts.py` defines shared data objects:
  - `Chunk`, `RetrievalResult`, `ConstraintSpec`, `ReliabilityResult`, `LocalizationResult`
- `core/settings.py` centralizes runtime knobs:
  - retrieval weights
  - web rag controls (timeouts, token budget, quality ratio)
  - reliability/localization thresholds
  - provider selection and retry knobs
  - latency knobs:
    - LLM prompt cache (`enable_llm_prompt_cache`, TTL/max entries)
    - query embedding cache (`enable_query_embedding_cache`, TTL/max entries)
  - SLO target values

### Ingestion Pipeline

- `features/ingestion/loader.py` routes by extension.
- `features/ingestion/structured_loader.py` handles text-like/structured formats.
  - Includes explicit byte parsing for `docx`, `pptx`, `xlsx`, plus `csv/json/txt/html` handling.
- `features/ingestion/pdf_parser.py` handles PDF text extraction.
- `features/ingestion/image_loader.py` delegates to multimodal extractor.
- `features/ingestion/audio_video_loader.py` currently uses adapter placeholder behavior for transcript text.

### Multimodal

- `features/multimodal/extractor.py` controls image extraction mode and metadata.
- `features/generation/vision_image.py` provides vision-LLM extraction path when provider keys are configured.

### Retrieval Stack

- `infra/vector_store.py` semantic FAISS index + metadata persistence.
- `infra/lexical_store.py` SQLite lexical index with FTS5-backed lexical retrieval path.
- `infra/hype_store.py` HyPE FAISS index.
- `infra/embedder.py` multilingual embedder + deterministic fallback + query embedding cache.
- `features/retrieval/service.py` orchestrates retrieval + scoring fusion.
- `features/web_rag/loader.py` discovers/fetches/extracts web pages and applies quality gate.
  - Includes fallback behavior for no-provider environments to keep web path testable.
  - Uses async concurrent candidate fetch/extract and shared sync client for provider discovery.
- `features/web_rag/quality_gate.py` applies DOM-density and boilerplate filtering.

### Generation and Reliability

- `features/generation/llm_client.py` provider-routed generation/translation with prompt+translation cache.
- `features/generation/groq_client.py` and `openrouter_client.py` use shared persistent HTTP clients (connection reuse).
- `features/generation/prompt_builder.py` assembles final answer prompt with language constraints.
- `features/generation/hype_generator.py` creates hypothetical questions per chunk.
  - Enforces exact output count (`hype_questions_per_chunk`) via deterministic fallback padding.
- `features/generation/service.py` executes:
  - generate -> reliability -> citation verification -> localization
- `features/reliability/engine.py` validates structural constraints with deeper failure-class repair logic:
  - item-count repair by format type (`numbered`/`bullet`/`mcq`)
  - missing-section completion
  - word-range/exact-count corrective rewrite
- `features/citations/verifier.py` checks claim support against retrieved chunks.
- `features/localization/language_detector.py` and `features/localization/localizer.py` handle language routing and drift checks.

### Observability

- `core/logger.py` emits structured JSON events and redacts secrets.
- `core/metrics.py` tracks reliability/citation/drift/latency and methodology buckets.
- `api/routes/metrics.py` exposes current snapshot + SLO targets.

## Frontend (`frontend/src`)

### Workbench

- `pages/Workbench.tsx` hosts two main modes:
  - `Web RAG`
  - `Upload + Ask`
- Displays upload panel, ask panel, HyPE preview, trace components.

### Upload and Ask UX

- `components/UploadPanel.tsx`
  - file selection/drag-drop
  - build index action (sync path or worker mode toggle)
  - worker upload submit + poll flow via `POST /workers/upload`
  - clears HyPE preview at new run start
  - emits upload summary (files/chunks/generated questions)
- `components/AskPanel.tsx` and `components/WebAskPanel.tsx`
  - query controls + language selection + mode toggles
  - microphone speech-recognition capture to populate prompt (`🎤` icon button)
  - request cancellation (`AbortController`) to avoid stale response overwrite
- `components/WebAskPanel.tsx`
  - incremental streaming render for web/both queries via `/query/stream`
  - React Query integration for ask/corpus mutations and metrics query

### Trace and Citation UI

- `components/HypeTraceFlow.tsx` renders stage timeline and chunk-level details.
- `components/AnswerWithCitations.tsx` and `CitationSidePanel.tsx` support citation inspection.

## Data and Runtime Artifacts

Common runtime outputs under `backend/data/`:

- `faiss_index/` - semantic/hype indexes and lexical DB
- `processed/` - reliability logs, conversation/memory storage
- `logs/` - structured HTTP/LLM/Web logs

## Tests and Validation

- `backend/tests/unit` - narrow behavior checks (loader, localization, reliability, etc.)
- `backend/tests/integration` - API and flow tests
- `backend/tests/perf` - latency smoke checks
- `backend/scripts` - ad-hoc benchmark and edge-case runners
- Manual smoke now includes:
  - worker upload lifecycle (`queued -> running -> completed`)
  - SSE stream event flow (`token` + `final`)
  - frontend cancellation behavior in ask flows

## Current Known Constraints

- Some full integration runs can be unstable on Windows/Python 3.12 due occasional Torch access violations in embedding stack initialization.
- Live web grounding quality depends on configured provider keys and network reachability.
- Vision extraction quality depends on configured vision provider availability.
- LLM-provider-missing environments fall back to deterministic/echo behavior, which is useful for wiring smoke tests but not quality benchmarking.

