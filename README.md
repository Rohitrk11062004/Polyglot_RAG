# HyPE

A multilingual, multimodal Retrieval-Augmented Generation (RAG) platform focused on grounded answers, reliability controls, and production-facing observability.

## What It Does

- Ingests documents and media (`PDF`, `DOCX`, `PPTX`, `XLSX`, `CSV`, `HTML`, `JSON`, `TXT/MD`, images, audio/video).
- Builds hybrid retrieval over semantic vectors, lexical index, and HyPE-style hypothetical prompts.
- Supports query modes: `documents`, `web`, and `both`.
- Applies reliability and faithfulness checks before final response:
  - structural constraints
  - citation verification
  - localization drift checks
- Exposes backend APIs for indexing, querying, health, metrics, workers, and integrity checks.

## Architecture (High Level)

- **Backend**: FastAPI (`backend/src`)
  - Retrieval: FAISS + lexical + HyPE fusion
  - Generation: provider-routed LLM client (Groq/OpenRouter)
  - Reliability: constraint engine + citation verification + localization
  - Web RAG: provider chain + quality filtering + no-info refusal guard
- **Frontend**: React + Vite (`frontend/src`)
  - Workbench with Upload+Ask and Web RAG flows
  - HyPE preview, citations panel, runtime trace views
- **Runtime data**: indexes/logs/metrics under `backend/data`

## Key Endpoints

- `POST /query`
- `POST /index`
- `POST /upload` (compat flow)
- `POST /ask` (compat flow)
- `GET /metrics`
- `GET /health`
- `GET /ops/index/integrity`
- `POST /workers/index`

## Tech Stack

- Python, FastAPI, Pydantic
- FAISS, sentence-transformers (`BAAI/bge-m3`)
- SQLite lexical store
- Groq / OpenRouter provider routing
- PaddleOCR + multimodal extraction adapters
- React, TypeScript, Vite

## Run Locally

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

## Validation and Quality

- Unit/integration/perf test suites under `backend/tests`
- Runtime metrics exposed at `/metrics`
- Structured logs in `backend/data/logs`
- Reliability attempts logged to `backend/data/processed/reliability.jsonl`

## Documentation

Detailed project docs are consolidated in `docs/`, including:

- `CODEBASE_DETAILS.md`
- `TODO_TOMORROW.md`
- `TO_DO.md`
- `DEPLOY.md`
- `MULTILINGUAL_METRICS_EXECUTION_PLAN.md`

