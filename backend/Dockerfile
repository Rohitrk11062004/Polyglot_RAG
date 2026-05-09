# Hugging Face Spaces (Docker) — FastAPI backend
# Space settings: set Dockerfile location to `backend/Dockerfile` if the repo root is HyPE.
# Add secrets in Space → Settings → Variables: GROQ_API_KEY, PRIMARY_SEARCH_API_KEY, etc.

FROM python:3.11-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY src ./src

# Writable dirs for indexes / logs / sqlite (ephemeral on free Spaces unless you add storage)
RUN mkdir -p data/faiss_index data/processed data/logs

ENV PYTHONUNBUFFERED=1
# Match paths to WORKDIR /app (settings defaults use backend/data for local monorepo layout)
ENV VECTOR_INDEX_PATH=data/faiss_index/index.faiss
ENV VECTOR_METADATA_PATH=data/faiss_index/metadata.json
ENV LEXICAL_DB_PATH=data/faiss_index/lexical_index.db
ENV HYPE_INDEX_PATH=data/faiss_index/hype_index.faiss
ENV HYPE_METADATA_PATH=data/faiss_index/hype_metadata.json
ENV RELIABILITY_LOG_PATH=data/processed/reliability.jsonl
ENV CONVERSATION_DB_PATH=data/processed/conversations.db
# HF Spaces sets PORT (often 7860)
ENV PORT=7860

EXPOSE 7860

CMD sh -c "uvicorn src.api.main:app --host 0.0.0.0 --port ${PORT}"
