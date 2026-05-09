from fastapi import APIRouter
from fastapi import HTTPException
from time import perf_counter

from src.api.deps import hype_generator, hype_store, ingestion_pipeline, lexical_store, vector_store
from src.features.retrieval.methodologies import resolve_methodology
from src.api.schemas.index import IndexRequest, IndexResponse
from src.core.metrics import metrics_store
from src.features.generation.hype_parallel import generate_hype_rows

router = APIRouter(prefix="/index", tags=["index"])


@router.post("", response_model=IndexResponse)
def index_text(payload: IndexRequest) -> IndexResponse:
    started = perf_counter()
    if _looks_binary(payload.text):
        raise HTTPException(
            status_code=400,
            detail="Binary-looking payload rejected. Use /upload multipart endpoint for files.",
        )
    chunks = ingestion_pipeline.ingest_source(payload.source, payload.text)
    vector_store.add(chunks)
    lexical_store.add(chunks)
    if resolve_methodology(payload.methodology).BUILD_HYPE_AT_INDEX:
        hype_rows, _questions_by_chunk, _meta = generate_hype_rows(chunks, hype_generator)
        hype_store.add_hype_embeddings(hype_rows)
    latency_ms = (perf_counter() - started) * 1000.0
    metrics_store.record_indexing(latency_ms=latency_ms)
    return IndexResponse(indexed_chunks=len(chunks), source=payload.source, latency_ms=round(latency_ms, 2))


def _looks_binary(text: str) -> bool:
    if not text:
        return False
    sample = text[:4000]
    suspicious = 0
    for ch in sample:
        code = ord(ch)
        if code == 0:
            return True
        if code < 9 or (13 < code < 32):
            suspicious += 1
    return suspicious > max(8, int(len(sample) * 0.05))

