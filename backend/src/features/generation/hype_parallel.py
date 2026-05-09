from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from time import perf_counter

from src.core.contracts import Chunk
from src.core.logger import log_event
from src.core.settings import settings
from src.features.generation.errors import RateLimitedError
from src.features.generation.hype_generator import HyPEGenerator


def generate_hype_rows(
    chunks: list[Chunk],
    hype_generator: HyPEGenerator,
    *,
    include_questions_by_chunk: bool = False,
) -> tuple[list[dict], list[dict], dict]:
    """
    Generate HyPE rows for storage.

    Returns:
      - hype_rows: [{"hype_text": str, "chunk": chunk.__dict__}, ...]
      - questions_by_chunk: optional debug list (same shape used by compat/worker upload paths)
      - meta: timings + whether concurrency was reduced
    """
    started = perf_counter()
    target_parallelism = max(int(settings.hype_parallelism), int(settings.hype_parallelism_min))
    target_parallelism = max(1, target_parallelism)

    log_event("hype_parallel_started", chunks=len(chunks), parallelism=target_parallelism)

    hype_rows: list[dict] = []
    questions_by_chunk: list[dict] = []
    reduced_parallelism = False

    remaining: list[Chunk] = list(chunks)

    def run_one(chunk: Chunk) -> tuple[Chunk, list[str]]:
        return chunk, hype_generator.generate_for_chunk(chunk)

    def record(chunk: Chunk, questions: list[str]) -> None:
        if include_questions_by_chunk:
            questions_by_chunk.append(
                {
                    "source": chunk.source,
                    "chunk_id": chunk.metadata.get("chunk_id") if isinstance(chunk.metadata, dict) else None,
                    "chunk_preview": (chunk.text or "")[:220],
                    "questions": questions,
                }
            )
        for q in questions:
            hype_rows.append({"hype_text": q, "chunk": chunk.__dict__})

    # Phase 1: attempt bounded parallel generation.
    if target_parallelism > 1 and remaining:
        try:
            with ThreadPoolExecutor(max_workers=target_parallelism) as ex:
                futures = {ex.submit(run_one, c): c for c in remaining}
                remaining = []
                draining = False
                for fut in as_completed(futures):
                    try:
                        chunk, questions = fut.result()
                        record(chunk, questions)
                    except RateLimitedError as e:
                        # Adaptive strategy: reduce concurrency for the remainder of this job.
                        reduced_parallelism = True
                        chunk = futures.get(fut)
                        if chunk is not None:
                            remaining.append(chunk)
                        log_event(
                            "hype_parallel_rate_limited",
                            provider=getattr(e, "provider", "unknown"),
                            model=getattr(e, "model", "unknown"),
                            reduced_to=1,
                        )
                        # Cancel tasks that haven't started; any tasks that are already running will be
                        # drained (we'll collect their results/errors) and any rate-limited chunks will
                        # be retried sequentially.
                        for pending_fut, chunk in futures.items():
                            if pending_fut is fut:
                                continue
                            if not pending_fut.done() and pending_fut.cancel():
                                remaining.append(chunk)
                        draining = True
                        # Continue draining already-running tasks so we don't drop work.
                    except Exception:
                        # Non-rate-limit failures: retry sequentially for safety.
                        chunk = futures.get(fut)
                        if chunk is not None:
                            remaining.append(chunk)
                if draining:
                    # Any chunks that were in-flight but failed due to rate limiting (or other errors)
                    # are already added back to `remaining` above.
                    pass
        except Exception:
            # If executor itself fails, fall back to sequential for safety.
            remaining = list(chunks)
            hype_rows.clear()
            questions_by_chunk.clear()

    # Phase 2: sequential fallback (either due to rate limit or parallelism=1).
    if not hype_rows and remaining == list(chunks):
        # We didn't do the parallel phase (or it was reset): treat all as remaining.
        remaining = list(chunks)

    if remaining:
        for chunk in remaining:
            questions = hype_generator.generate_for_chunk(chunk)
            record(chunk, questions)

    wall_ms = round((perf_counter() - started) * 1000.0, 2)
    meta = {
        "parallelism_requested": target_parallelism,
        "parallelism_reduced": reduced_parallelism,
        "wall_ms": wall_ms,
        "chunks": len(chunks),
        "hype_rows": len(hype_rows),
    }
    log_event("hype_parallel_completed", **meta)
    return hype_rows, questions_by_chunk, meta

