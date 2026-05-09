from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

from src.api.deps import hype_generator, hype_store, ingestion_pipeline, lexical_store, vector_store
from src.core.logger import log_event
from src.core.metrics import metrics_store
from src.features.generation.hype_parallel import generate_hype_rows
from src.features.retrieval.methodologies import resolve_methodology
from src.workers.job_store import job_store

executor = ThreadPoolExecutor(max_workers=2)


def submit_index_job(source: str, text: str, methodology: str = "hype") -> str:
    record = job_store.create({"source": source, "text": text, "methodology": methodology})
    executor.submit(_run_index_job, record.job_id)
    return record.job_id


def submit_upload_job(files: list[dict], methodology: str = "hype", replace_existing: bool = True) -> str:
    record = job_store.create({"files": files, "methodology": methodology, "replace_existing": replace_existing})
    log_event("worker_upload_submitted", job_id=record.job_id, files=len(files), methodology=methodology)
    executor.submit(_run_upload_job, record.job_id)
    return record.job_id


def _run_index_job(job_id: str) -> None:
    job_store.update(job_id, status="running")
    started = perf_counter()
    rec = job_store.get(job_id)
    if not rec:
        return
    source = str(rec.payload.get("source") or "")
    text = str(rec.payload.get("text") or "")
    method_mod = resolve_methodology(rec.payload.get("methodology"))
    try:
        chunks = ingestion_pipeline.ingest_source(source, text)
        vector_store.add(chunks)
        lexical_store.add(chunks)
        hype_rows: list[dict] = []
        if method_mod.BUILD_HYPE_AT_INDEX:
            hype_rows, _questions_by_chunk, _meta = generate_hype_rows(chunks, hype_generator)
            hype_store.add_hype_embeddings(hype_rows)
        job_store.update(
            job_id,
            status="completed",
            result={
                "indexed_chunks": len(chunks),
                "source": source,
                "methodology": method_mod.NAME,
                "hype_prompts_indexed": len(hype_rows),
                "indexing_latency_ms": round((perf_counter() - started) * 1000.0, 2),
            },
        )
        metrics_store.record_worker_job(success=True)
    except Exception as e:
        job_store.update(job_id, status="failed", error=str(e))
        metrics_store.record_worker_job(success=False)


def _run_upload_job(job_id: str) -> None:
    job_store.update(job_id, status="running")
    log_event("worker_upload_started", job_id=job_id)
    started = perf_counter()
    rec = job_store.get(job_id)
    if not rec:
        return
    method_mod = resolve_methodology(rec.payload.get("methodology"))
    files = rec.payload.get("files") or []
    replace_existing = bool(rec.payload.get("replace_existing", True))
    total_chunks = 0
    total_hype = 0
    indexed_files = 0
    generated_questions_by_chunk: list[dict] = []
    try:
        if replace_existing:
            vector_store.clear()
            lexical_store.clear()
            hype_store.clear()
        for file_row in files:
            source = str(file_row.get("filename") or "uploaded_file")
            b64 = str(file_row.get("content_base64") or "")
            content = base64.b64decode(b64.encode("utf-8"))
            chunks = ingestion_pipeline.ingest_upload(source, content)
            if not chunks:
                continue
            log_event("worker_upload_file_ingested", job_id=job_id, source=source, chunks=len(chunks))
            vector_store.add(chunks)
            lexical_store.add(chunks)
            hype_rows: list[dict] = []
            if method_mod.BUILD_HYPE_AT_INDEX:
                hype_rows, questions_by_chunk, _meta = generate_hype_rows(
                    chunks,
                    hype_generator,
                    include_questions_by_chunk=True,
                )
                generated_questions_by_chunk.extend(questions_by_chunk)
                job_store.update(
                    job_id,
                    status="running",
                    result={
                        "documents": indexed_files,
                        "chunks": total_chunks + len(chunks),
                        "methodology": method_mod.NAME,
                        "hype_prompts_indexed": total_hype + len(hype_rows),
                        "generated_questions_by_chunk": generated_questions_by_chunk,
                    },
                )
                log_event(
                    "worker_upload_file_hype_indexed",
                    job_id=job_id,
                    source=source,
                    chunks=len(chunks),
                    hype_prompts=len(hype_rows),
                    generated_chunks=len(generated_questions_by_chunk),
                )
                hype_store.add_hype_embeddings(hype_rows)
            indexed_files += 1
            total_chunks += len(chunks)
            total_hype += len(hype_rows)
            job_store.update(
                job_id,
                status="running",
                result={
                    "documents": indexed_files,
                    "chunks": total_chunks,
                    "methodology": method_mod.NAME,
                    "hype_prompts_indexed": total_hype,
                    "generated_questions_by_chunk": generated_questions_by_chunk,
                },
            )
            log_event(
                "worker_upload_progress",
                job_id=job_id,
                indexed_files=indexed_files,
                total_chunks=total_chunks,
                hype_prompts_indexed=total_hype,
            )
        job_store.update(
            job_id,
            status="completed",
            result={
                "documents": indexed_files,
                "chunks": total_chunks,
                "methodology": method_mod.NAME,
                "hype_prompts_indexed": total_hype,
                "generated_questions_by_chunk": generated_questions_by_chunk,
                "indexing_latency_ms": round((perf_counter() - started) * 1000.0, 2),
            },
        )
        log_event(
            "worker_upload_completed",
            job_id=job_id,
            documents=indexed_files,
            chunks=total_chunks,
            hype_prompts_indexed=total_hype,
            indexing_latency_ms=round((perf_counter() - started) * 1000.0, 2),
        )
        metrics_store.record_worker_job(success=True)
    except Exception as e:
        job_store.update(job_id, status="failed", error=str(e))
        log_event("worker_upload_failed", job_id=job_id, error=str(e))
        metrics_store.record_worker_job(success=False)

