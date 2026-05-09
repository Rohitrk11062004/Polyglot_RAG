# Latency and Reliability Upgrade Plan

## Objectives
- Reduce perceived response time for query flows (`documents`, `web`, `both`).
- Lower backend compute cost and repeated work (LLM + embedding + lexical retrieval).
- Improve resilience for long-running operations and flaky networks.
- Roll out safely using feature flags, incremental migration, and measurable checks.

## Phased Rollout

```mermaid
flowchart TD
  phase1[Phase1 FastUXWins] --> phase2[Phase2 CachingAndRetrieval]
  phase2 --> phase3[Phase3 StreamingAndAsyncIO]
  phase3 --> phase4[Phase4 WorkerAndReliabilityDeepening]
  phase4 --> phase5[Phase5 FrontendDataLayer]
```

## Phase 1: Fast UX and Safety Wins

### Scope
- Add frontend request cancellation + stale-response guards:
  - `frontend/src/lib/api.ts`
  - `frontend/src/components/AskPanel.tsx`
  - `frontend/src/components/WebAskPanel.tsx`
- Add shared outbound HTTP client pooling for provider and web paths:
  - `backend/src/features/web_rag/loader.py`
  - generation provider clients under `backend/src/features/generation/`

### Acceptance
- Rapid repeated submits do not produce out-of-order UI updates.
- Lower connection/setup overhead in repeated request traces.

## Phase 2: Caching and Retrieval Hot Path

### Scope
- Add prompt/completion cache:
  - `backend/src/features/generation/llm_client.py`
  - knobs in `backend/src/core/settings.py`
- Add query embedding cache and standardize `embed_many` usage:
  - `backend/src/infra/embedder.py`
  - `backend/src/infra/vector_store.py`
  - `backend/src/infra/hype_store.py`
- Replace lexical hot path Python scan with indexed SQL/FTS strategy:
  - `backend/src/infra/lexical_store.py`

### Acceptance
- Repeat-query p50 latency drops measurably.
- Retrieval CPU utilization decreases for lexical-heavy prompts.

## Phase 3: Streaming and Async Web I/O

### Scope
- Add SSE streaming route (`/query` stream mode):
  - `backend/src/api/web_rag/router.py`
- Add incremental frontend rendering path:
  - `frontend/src/lib/api.ts`
  - `frontend/src/components/AskPanel.tsx`
  - `frontend/src/components/WebAskPanel.tsx`
- Migrate web loader to async I/O (`AsyncClient` + gather):
  - `backend/src/features/web_rag/loader.py`

### Acceptance
- Lower time-to-first-token compared to one-shot response mode.
- Web fetch success rate and no-info behavior remain correct.

## Phase 4: Workerized Upload and Reliability Deepening

### Scope
- Use worker indexing flow from frontend for heavy uploads:
  - backend already has `backend/src/api/routes/workers.py`
  - integrate in `frontend/src/components/UploadPanel.tsx`
- Strengthen reliability repair loop with structured failure handlers:
  - `backend/src/features/reliability/engine.py`
  - ensure metrics alignment in `backend/src/core/metrics.py`

### Acceptance
- Large uploads do not block synchronous request lifecycle.
- Constraint compliance and repair pass rates improve.

## Phase 5: Frontend Data Layer Standardization

### Scope
- Migrate ask/web/metrics to React Query with retry/backoff/stale-time:
  - `frontend/src/main.tsx`
  - `frontend/src/lib/api.ts`
  - ask/web panel components

### Acceptance
- Stable loading/error states across screens.
- Fewer duplicate calls and smoother refresh behavior.

## Cross-Cutting Guardrails

- Add feature flags in `backend/src/core/settings.py`:
  - `enable_query_streaming`
  - `enable_llm_prompt_cache`
  - `enable_query_embedding_cache`
  - `enable_async_web_loader`
- Keep existing endpoint compatibility (`/ask`, `/query`, `/upload`) during migration.
- Add integration tests before enabling new paths by default.

## Validation Matrix

- Backend:
  - p50/p95 total latency
  - retrieval latency p50/p95
  - error rate
  - reliability and citation pass rates
- Frontend:
  - cancellation correctness
  - no stale render after rapid submits
  - streaming UX continuity
- Web mode:
  - no-info guard parity
  - citation/source parity after async migration

## Suggested PR Order
1. AbortController + stale guard.
2. Shared HTTP client pooling.
3. Prompt/completion cache.
4. Embedding cache + `embed_many` cleanup.
5. Lexical FTS/indexed path.
6. SSE backend + frontend incremental render.
7. Async web loader migration.
8. Workerized upload UI flow.
9. Reliability engine enhancements.
10. React Query migration for ask/metrics flows.

