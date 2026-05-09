"""HTTP surface for POST /query (documents, web, both). Web path uses transient HyPE hybrid retrieval."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from fastapi import APIRouter
from fastapi import HTTPException
from fastapi import Request
from fastapi.responses import StreamingResponse
from time import perf_counter

from src.api.deps import conversation_store, generation_service, hype_generator, retrieval_service, web_loader
from src.api.schemas.query import QueryRequest, QueryResponse
from src.core.logger import clip_text, log_event
from src.core.contracts import ConstraintSpec
from src.core.langsmith import ls_span
from src.core.metrics import metrics_store
from src.core.settings import settings
from src.features.judge.consensus import JudgeConsensus
from src.features.localization.language_detector import LanguageDetector
from src.features.web_rag.transient_hype_retrieval import retrieve_web_with_transient_hype
from src.utils.eval_logger import EvalLogger

router = APIRouter(prefix="/query", tags=["web-rag", "query"])
language_detector = LanguageDetector()


def _sources_from_chunks(chunks: list) -> list[dict]:
    out: list[dict] = []
    for c in chunks[:12]:
        out.append(
            {
                "title": c.source,
                "url": c.source_url or "",
                "source_mode": c.source_mode,
                "score": round(float(c.score), 6),
                "semantic_score": round(float(c.semantic_score), 6),
                "lexical_score": round(float(c.lexical_score), 6),
                "hype_score": round(float(c.hype_score), 6),
            }
        )
    return out


def _score_breakdown(chunks: list) -> list[dict]:
    out: list[dict] = []
    for c in chunks[:12]:
        out.append(
            {
                "source": c.source,
                "url": c.source_url or "",
                "source_mode": c.source_mode,
                "chunk_id": c.metadata.get("chunk_id"),
                "semantic_score": round(float(c.semantic_score), 6),
                "lexical_score": round(float(c.lexical_score), 6),
                "hype_score": round(float(c.hype_score), 6),
                "fused_score": round(float(c.score), 6),
            }
        )
    return out


@router.post("", response_model=QueryResponse)
def run_query(payload: QueryRequest, request: Request) -> QueryResponse:
    started = perf_counter()
    stage_started = perf_counter()
    stage_latencies: dict[str, float] = {}
    request_id = getattr(request.state, "request_id", "")
    retrieval_latency_ms = 0.0
    try:
        with ls_span(
            "api.query",
            inputs={
                "query": payload.query,
                "source_mode": payload.source_mode,
                "methodology": payload.methodology,
                "conversation_id": payload.conversation_id,
                "target_lang": payload.target_lang,
            },
            metadata={"route": "/query"},
        ):
            if payload.source_mode == "web":
                raw_web, no_info = web_loader.load(payload.query)
                stage_latencies["web_load_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
                stage_started = perf_counter()
                if no_info:
                    early_ms = (perf_counter() - started) * 1000.0
                    log_event(
                        "web_query_early_exit",
                        reason="no_usable_chunks",
                        query_preview=clip_text(payload.query, settings.log_payload_preview_chars),
                        latency_ms=round(early_ms, 2),
                    )
                    try:
                        EvalLogger().write(
                            {
                                "query": payload.query,
                                "intent": "qa",
                                "route": {"mode": payload.source_mode},
                                "routed_top_k": 0,
                                "retrieved_count": 0,
                                "response_language": payload.target_lang or "en",
                                "confidence": 0.2,
                                "self_rag": {"faithfulness": 0.0, "usefulness": 0.0},
                                "judge": {
                                    "overall_score": 0.2,
                                    "verdict": "fail",
                                    "notes": "no_reliable_web_sources",
                                    "consensus_meta": {"judges": 0, "providers": [], "scores": [], "disagreement": 0.0},
                                },
                                "judge_consensus": {"judges": 0, "providers": [], "scores": [], "disagreement": 0.0},
                                "grounding": {"support_ratio": 0.0, "supported_sentences": 0, "total_sentences": 0},
                                "citations": {"claim_support_ratio": 0.0, "is_valid": False},
                                "refused": True,
                                "refusal_reason": "no_reliable_web_sources",
                            }
                        )
                    except Exception:
                        pass
                    return QueryResponse(
                        answer="No reliable web sources found for this query.",
                        no_info=True,
                        reliability_passed=False,
                        citation_passed=False,
                        drift_score=0.0,
                        methodology=payload.methodology,
                        sources=[],
                        request_id=request_id,
                        latency_ms=round(early_ms, 2),
                        stage_latencies_ms=stage_latencies,
                        overall_confidence=0.2,
                        confidence_badge="low",
                        faithfulness_score=0.0,
                        usefulness_score=0.0,
                        judge={
                            "overall_score": 0.2,
                            "verdict": "fail",
                            "notes": "no_reliable_web_sources",
                            "consensus_meta": {"judges": 0, "providers": [], "scores": [], "disagreement": 0.0},
                        },
                        grounding={"support_ratio": 0.0, "supported_sentences": 0, "total_sentences": 0},
                        citations={"claim_support_ratio": 0.0, "is_valid": False},
                    )
                chunks = retrieve_web_with_transient_hype(payload.query, raw_web, hype_generator)
                stage_latencies["web_rank_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
                stage_started = perf_counter()
                no_info = False
                retrieval_latency_ms = stage_latencies.get("web_load_ms", 0.0) + stage_latencies.get("web_rank_ms", 0.0)
            elif payload.source_mode == "both":
                with ThreadPoolExecutor(max_workers=2) as pool:
                    docs_future = pool.submit(retrieval_service.retrieve_documents, payload.query, None, payload.methodology)
                    web_future = pool.submit(web_loader.load, payload.query)
                    docs = docs_future.result().chunks
                    web_raw, _ = web_future.result()
                stage_latencies["parallel_retrieve_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
                stage_started = perf_counter()
                web_ranked = retrieve_web_with_transient_hype(payload.query, web_raw, hype_generator)
                chunks = retrieval_service.fuse_and_rerank(docs, web_ranked)
                stage_latencies["web_rank_and_fuse_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
                stage_started = perf_counter()
                no_info = len(chunks) == 0
                retrieval_latency_ms = stage_latencies.get("parallel_retrieve_ms", 0.0) + stage_latencies.get("web_rank_and_fuse_ms", 0.0)
            else:
                result = retrieval_service.retrieve_documents(payload.query, methodology=payload.methodology)
                chunks, no_info = result.chunks, result.no_info
                stage_latencies["doc_retrieve_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
                stage_started = perf_counter()
                retrieval_latency_ms = stage_latencies.get("doc_retrieve_ms", 0.0)

            memory_context = _build_memory_context(payload.conversation_id)
            constraints = ConstraintSpec(
                exact_word_count=payload.exact_word_count,
                required_item_count=payload.required_item_count,
                format_type=payload.format_type,
                min_word_count=5,
                max_word_count=300,
            )
            resolved = language_detector.resolve_response_language(payload.query)
            resolved_lang = payload.target_lang
            if (
                (not resolved_lang or str(resolved_lang).strip().lower() == "en")
                and resolved["language_code"] != "en"
                and resolved["reason"] in {"explicit_mention", "transliterated_input"}
            ):
                resolved_lang = resolved["language_code"]
            if not resolved_lang:
                resolved_lang = resolved["language_code"]
            generated = generation_service.generate(
                payload.query,
                chunks,
                resolved_lang,
                constraints=constraints,
                memory_context=memory_context,
                methodology=payload.methodology,
                llm_provider=payload.llm_provider,
            )
            stage_latencies["generation_pipeline_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
            stage_started = perf_counter()
            response = QueryResponse(
                answer=generated["answer"],
                no_info=no_info,
                reliability_passed=generated["reliability"].passed,
                citation_passed=generated["citation"].passed,
                drift_score=generated["localization"].drift_score,
                methodology=payload.methodology,
                sources=_sources_from_chunks(chunks),
                score_breakdown=_score_breakdown(chunks),
                reliability={
                    "attempts": generated["reliability"].attempts,
                    "passed": generated["reliability"].passed,
                    "failure_class": generated["reliability"].failure_class,
                },
                citation={
                    "passed": generated["citation"].passed,
                    "faithfulness_score": generated["citation"].faithfulness_score,
                    "unsupported_claims": generated["citation"].unsupported_claims[:5],
                },
                localization={
                    "target_lang": resolved_lang,
                    "drift_score": generated["localization"].drift_score,
                    "passed": generated["localization"].passed,
                    "retries": generated["localization"].retries,
                },
                request_id=request_id,
                retrieval_latency_ms=round(retrieval_latency_ms, 2),
            )
            faithfulness_score = float(generated["citation"].faithfulness_score)
            usefulness_score = 1.0 if generated["reliability"].passed else 0.5
            judge_result = {
                "retrieval": {"relevance": 0.7, "coverage": 0.7, "noise": 0.7},
                "generation": {
                    "faithfulness": faithfulness_score,
                    "completeness": usefulness_score,
                    "language_adherence": 1.0 if generated["localization"].passed else 0.5,
                },
                "overall_score": (faithfulness_score + usefulness_score + 0.7) / 3.0,
                "verdict": "pass" if generated["citation"].passed and generated["reliability"].passed else "caution",
                "notes": "heuristic_judge",
                "consensus_meta": {"judges": 1, "providers": [], "scores": [], "disagreement": 0.0},
            }
            if settings.enable_llm_judge:
                context_preview = "\n\n".join(c.text[:500] for c in chunks[:3])
                judge_result = JudgeConsensus(provider_hint=payload.llm_provider).evaluate(
                    query=payload.query,
                    answer=generated["answer"],
                    context_preview=context_preview,
                )
            overall_confidence = max(
                0.0,
                min(
                    1.0,
                    (
                        0.4 * float(judge_result.get("overall_score", 0.5))
                        + 0.35 * faithfulness_score
                        + 0.25 * usefulness_score
                    ),
                ),
            )
            response.overall_confidence = overall_confidence
            response.confidence_badge = "high" if overall_confidence >= 0.8 else ("medium" if overall_confidence >= 0.6 else "low")
            response.faithfulness_score = faithfulness_score
            response.usefulness_score = usefulness_score
            response.judge = judge_result
            response.grounding = {"support_ratio": faithfulness_score, "supported_sentences": 0, "total_sentences": 0}
            response.citations = {"claim_support_ratio": faithfulness_score, "is_valid": generated["citation"].passed}
            stage_latencies["response_build_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
        latency_ms = (perf_counter() - started) * 1000.0
        response.latency_ms = round(latency_ms, 2)
        response.retrieval_latency_ms = round(retrieval_latency_ms, 2)
        response.stage_latencies_ms = stage_latencies
        metrics_store.record(
            no_info=response.no_info,
            reliability_passed=response.reliability_passed,
            citation_passed=response.citation_passed,
            drift_score=response.drift_score,
            latency_ms=latency_ms,
            localization_retries=generated["localization"].retries,
            used_citation_fallback=not generated["citation"].passed,
            methodology=payload.methodology,
            retrieval_latency_ms=retrieval_latency_ms,
        )
        if payload.conversation_id:
            conversation_store.add_message(payload.conversation_id, "user", payload.query)
            conversation_store.add_message(payload.conversation_id, "assistant", response.answer)
        log_event(
            "query_completed",
            request_id=request_id,
            source_mode=payload.source_mode,
            methodology=payload.methodology,
            no_info=response.no_info,
            reliability_passed=response.reliability_passed,
            citation_passed=response.citation_passed,
            drift_score=response.drift_score,
            latency_ms=round(latency_ms, 2),
            stage_latencies_ms=stage_latencies,
        )
        if payload.source_mode in ("web", "both"):
            log_event(
                "web_query_pipeline",
                source_mode=payload.source_mode,
                query_preview=clip_text(payload.query, settings.log_payload_preview_chars),
                chunks_used=len(chunks),
                no_info=response.no_info,
                sources_count=len(response.sources),
                citation_passed=response.citation_passed,
                reliability_passed=response.reliability_passed,
                answer_preview=clip_text(response.answer, 500),
                latency_ms=round(latency_ms, 2),
                request_id=request_id,
            )
        try:
            EvalLogger().write(
                {
                    "query": payload.query,
                    "intent": "qa",
                    "route": {"mode": payload.source_mode},
                    "routed_top_k": len(chunks[:10]),
                    "retrieved_count": len(chunks),
                    "response_language": resolved_lang,
                    "confidence": float(response.overall_confidence or 0.5),
                    "self_rag": {
                        "faithfulness": float(response.faithfulness_score or 0.5),
                        "usefulness": float(response.usefulness_score or 0.5),
                    },
                    "judge": response.judge or {},
                    "judge_consensus": (response.judge or {}).get("consensus_meta", {}),
                    "grounding": response.grounding or {},
                    "citations": response.citations or {},
                    "refused": bool(response.no_info),
                    "refusal_reason": "no_info" if response.no_info else "",
                }
            )
        except Exception:
            pass
        return response
    except HTTPException:
        raise
    except Exception as e:
        metrics_store.record_query_failure()
        log_event("query_failed", source_mode=payload.source_mode, request_id=request_id, error=str(e))
        if payload.source_mode in ("web", "both"):
            log_event(
                "web_query_failed",
                source_mode=payload.source_mode,
                error=str(e),
            )
        raise HTTPException(status_code=500, detail="Query processing failed")


def _build_memory_context(conversation_id: str | None) -> str:
    if not conversation_id:
        return ""
    messages = conversation_store.get_messages(conversation_id, limit=settings.memory_last_turns + 20)
    if not messages:
        return ""
    tail = messages[-settings.memory_last_turns :]
    tail_text = "\n".join(f"{m['role']}: {m['content']}" for m in tail)
    older = messages[: max(0, len(messages) - settings.memory_last_turns)]
    if not older:
        return tail_text[: settings.answer_max_context_chars]
    summary_source = " ".join(m["content"] for m in older)
    summary = summary_source[: settings.memory_summary_chars]
    return f"Older summary: {summary}\nRecent turns:\n{tail_text}"[: settings.answer_max_context_chars]


@router.post("/stream")
async def run_query_stream(payload: QueryRequest, request: Request) -> StreamingResponse:
    def event_stream():
        try:
            result = run_query(payload, request)
            answer = result.answer or ""
            words = answer.split()
            partial: list[str] = []
            for i, word in enumerate(words):
                partial.append(word)
                if (i + 1) % 6 == 0 or i == len(words) - 1:
                    yield f"data: {json.dumps({'type': 'token', 'content': ' '.join(partial)})}\n\n"
                    time.sleep(0.01)
            yield f"data: {json.dumps({'type': 'final', 'payload': result.model_dump()})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
