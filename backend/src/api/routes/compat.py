from __future__ import annotations

import re
from pathlib import Path
from time import perf_counter

from fastapi import APIRouter, File, Form, UploadFile

from src.api.deps import generation_service, hype_generator, hype_store, ingestion_pipeline, lexical_store, retrieval_service, vector_store
from src.features.retrieval.methodologies import resolve_methodology
from src.core.contracts import Chunk, ConstraintSpec
from src.core.logger import log_event
from src.core.metrics import metrics_store
from src.api.deps import conversation_store
from src.core.langsmith import ls_span
from src.core.settings import settings
from src.features.generation.hype_parallel import generate_hype_rows
from src.features.localization.language_detector import LanguageDetector
from src.features.judge.consensus import JudgeConsensus
from src.utils.eval_logger import EvalLogger

router = APIRouter(tags=["compat"])
language_detector = LanguageDetector()


def _detect_response_language(payload: dict, question: str) -> str:
    target = str(payload.get("target_language") or payload.get("target_lang") or "").strip().lower()
    resolved = language_detector.resolve_response_language(question)
    # Frontend defaults to "en"; allow explicit/transliterated prompt intent to override it.
    if target in {"", "en"} and resolved["language_code"] != "en" and resolved["reason"] in {"explicit_mention", "transliterated_input"}:
        return resolved["language_code"]
    if target:
        return target
    return resolved["language_code"]


def _compat_confidence(citation_passed: bool, reliability_passed: bool) -> tuple[float, str]:
    if citation_passed and reliability_passed:
        return 0.9, "high"
    if reliability_passed:
        return 0.65, "medium"
    return 0.35, "low"


def _looks_garbled(text: str) -> bool:
    if not text or not text.strip():
        return True
    sample = text[:3000]
    control = sum(1 for c in sample if ord(c) < 32 and c not in "\n\r\t")
    replacement = sample.count("\ufffd")
    # Frequent PDF xref-ish rows are strong signal of corrupted context.
    xref_like = len(re.findall(r"\b\d{6,}\s+\d{5}\s+n\b", sample))
    return control > 6 or replacement > 3 or xref_like > 2


_QUERY_CONTENT_STOPWORDS = frozenset(
    {
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "what",
        "which",
        "who",
        "whom",
        "whose",
        "where",
        "when",
        "why",
        "how",
        "do",
        "does",
        "did",
        "done",
        "can",
        "could",
        "would",
        "should",
        "may",
        "might",
        "must",
        "to",
        "of",
        "in",
        "for",
        "on",
        "with",
        "from",
        "by",
        "as",
        "at",
        "or",
        "and",
        "but",
        "if",
        "this",
        "that",
        "these",
        "those",
        "it",
        "its",
        "i",
        "you",
        "we",
        "they",
        "he",
        "she",
        "my",
        "your",
        "tell",
        "me",
        "give",
        "please",
        "briefly",
        "explain",
        "describe",
        "define",
        "list",
        "name",
        "summary",
        "about",
        "into",
        "any",
        "some",
        "there",
        "here",
    }
)

# Queries like "explain the image" contain no lemmas from OCR/VLM text ("Encoder", …) — allow if corpus has an image upload.
_VISUAL_QUERY_MARKERS = frozenset(
    {
        "image",
        "images",
        "diagram",
        "diagrams",
        "figure",
        "figures",
        "picture",
        "pictures",
        "chart",
        "charts",
        "photo",
        "photos",
        "screenshot",
        "screenshots",
        "plot",
        "plots",
        "illustration",
        "illustrations",
    }
)


def _word_tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"\w+", (text or "").lower(), flags=re.UNICODE) if len(t) > 1}


def _expand_query_terms(terms: set[str]) -> set[str]:
    out = set(terms)
    for t in terms:
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            out.add(t[:-1])
    return out


def _query_content_terms(question: str) -> set[str]:
    raw = _word_tokens(question)
    return _expand_query_terms({t for t in raw if t not in _QUERY_CONTENT_STOPWORDS})


def _chunk_overlap_corpus_tokens(chunk: Chunk) -> set[str]:
    """Chunk text plus filename stem tokens (e.g. Transformer_Architecture.png → transformer, architecture)."""
    corpus = _word_tokens(chunk.text)
    stem = Path(chunk.source or "").stem
    if stem:
        stem_norm = re.sub(r"[_\-.]+", " ", stem)
        corpus |= _word_tokens(stem_norm)
    return corpus


def _chunk_is_visual_upload(chunk: Chunk) -> bool:
    src = (chunk.source or "").lower()
    if src.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
        return True
    meta = chunk.metadata or {}
    if meta.get("vision_llm_used") is True:
        return True
    mode = meta.get("extraction_mode")
    return mode in ("vlm", "ocr")


def _visual_deictic_overlap_boost(question: str, chunks: list[Chunk]) -> float:
    qwords = set(re.findall(r"\w+", question.lower(), flags=re.UNICODE))
    if not (qwords & _VISUAL_QUERY_MARKERS):
        return 0.0
    if any(_chunk_is_visual_upload(c) for c in chunks):
        return max(float(settings.compat_min_content_term_overlap), 0.2)
    return 0.0


def max_chunk_content_overlap(question: str, chunks: list[Chunk]) -> float:
    """Share of non-trivial query terms that appear in at least one chunk (best chunk wins)."""
    q = _query_content_terms(question)
    if not q:
        return 1.0
    best = 0.0
    for c in chunks:
        ct = _chunk_overlap_corpus_tokens(c)
        hit = len(q & ct) / len(q)
        best = max(best, hit)
    return max(best, _visual_deictic_overlap_boost(question, chunks))


def _should_use_memory(question: str) -> bool:
    q = (question or "").strip()
    if not q:
        return False
    # Use memory for short follow-ups; skip for standalone detailed prompts.
    if len(q.split()) >= 10:
        return False
    followup_markers = {"it", "this", "that", "these", "those", "they", "he", "she", "and", "also", "what", "why", "how"}
    tokens = {t.lower() for t in q.split()}
    return any(t in followup_markers for t in tokens)


def _is_broad_explainer_prompt(question: str) -> bool:
    q = (question or "").strip().lower()
    if not q:
        return False
    markers = {
        "explain",
        "detail",
        "details",
        "in detail",
        "paper",
        "uploaded corpus",
        "corpus",
        "overview",
        "summarize",
        "summary",
    }
    token_set = set(re.findall(r"\w+", q, flags=re.UNICODE))
    marker_hit = any(m in q for m in markers) or bool(token_set & {"explain", "paper", "overview", "summary"})
    return marker_hit and len(token_set) >= 4


def _is_explicit_followup(question: str) -> bool:
    q = (question or "").strip().lower()
    if not q:
        return False
    markers = {
        "it",
        "this",
        "that",
        "these",
        "those",
        "they",
        "he",
        "she",
        "also",
        "continue",
        "elaborate",
        "more",
        "previous",
        "above",
    }
    words = set(re.findall(r"\w+", q, flags=re.UNICODE))
    return bool(words & markers)


@router.post("/upload")
async def upload(
    files: list[UploadFile] = File(...),
    user_id: str = Form(default="default"),
    methodology: str = Form(default="hype"),
    replace_existing: bool = Form(default=True),
) -> dict:
    started = perf_counter()
    with ls_span(
        "api.compat.upload",
        inputs={"user_id": user_id, "file_count": len(files)},
        metadata={"route": "/upload"},
    ):
        all_chunks: list[dict] = []
        generated_questions_by_chunk: list[dict] = []
        source_counts: dict[str, int] = {}
        total_chunks = 0
        total_hype = 0
        docs = 0
        method_mod = resolve_methodology(methodology)
        method = method_mod.NAME
        if replace_existing:
            # New upload session should not mix with prior corpus by default.
            vector_store.clear()
            lexical_store.clear()
            hype_store.clear()
            log_event("upload_replaced_existing_corpus", user_id=user_id)
        for f in files:
            content = await f.read()
            source = f.filename or "uploaded_file"
            chunks = ingestion_pipeline.ingest_upload(source, content)
            chunks = [c for c in chunks if not _looks_garbled(c.text)]
            if not chunks:
                log_event("upload_skipped_empty_text", source=source, user_id=user_id)
                continue
            vector_store.add(chunks)
            lexical_store.add(chunks)
            if method_mod.BUILD_HYPE_AT_INDEX:
                hype_rows, questions_by_chunk, _meta = generate_hype_rows(
                    chunks,
                    hype_generator,
                    include_questions_by_chunk=True,
                )
                generated_questions_by_chunk.extend(questions_by_chunk)
                hype_store.add_hype_embeddings(hype_rows)
                total_hype += len(hype_rows)
            all_chunks.extend([c.__dict__ for c in chunks])
            docs += 1
            total_chunks += len(chunks)
            source_counts[source] = source_counts.get(source, 0) + len(chunks)
            log_event("upload_indexed_file", source=source, user_id=user_id, chunks=len(chunks))
        indexing_latency_ms = (perf_counter() - started) * 1000.0
        metrics_store.record_indexing(latency_ms=indexing_latency_ms)
        return {
            "ok": True,
            "documents": docs,
            "chunks": total_chunks,
            "index_name": f"user_{user_id}",
            "all_chunks": all_chunks,
            "indexed_chunks": total_chunks,
            "hype_count": total_hype,
            "methodology": method,
            "generated_questions_by_chunk": generated_questions_by_chunk,
            "source_counts": source_counts,
            "semantic_embeddings_shape": f"({total_chunks}, 32)",
            "indexing_latency_ms": round(indexing_latency_ms, 2),
        }


@router.post("/ask")
def ask(payload: dict) -> dict:
    started = perf_counter()
    stage_started = perf_counter()
    stage_latencies: dict[str, float] = {}
    question = str(payload.get("question") or payload.get("query") or "").strip()
    top_k = int(payload.get("k") or payload.get("top_k") or 5)
    methodology = str(payload.get("methodology") or "hype").strip().lower()
    llm_provider = str(payload.get("llm_provider") or "").strip().lower() or None
    user_id = str(payload.get("user_id", "default"))
    target_lang = _detect_response_language(payload, question)
    language_meta = language_detector.resolve_response_language(question, target_lang)
    conversation_id = str(payload.get("conversation_id") or f"compat_{user_id}")

    with ls_span(
        "api.compat.ask",
        inputs={"question": question, "top_k": top_k, "target_lang": target_lang, "conversation_id": conversation_id},
        metadata={"route": "/ask"},
    ):
        # Build bounded memory context from prior turns in this compat conversation.
        messages = conversation_store.get_messages(conversation_id, limit=settings.memory_last_turns + 20)
        memory_context = ""
        allow_memory = _should_use_memory(question)
        if settings.disable_memory_for_factual_qa and not _is_explicit_followup(question):
            allow_memory = False
        if messages and allow_memory:
            tail = messages[-settings.memory_last_turns :]
            tail_text = "\n".join(f"{m['role']}: {m['content']}" for m in tail if not _looks_garbled(str(m.get("content", ""))))
            older = messages[: max(0, len(messages) - settings.memory_last_turns)]
            if older:
                summary_source = " ".join(m["content"] for m in older if not _looks_garbled(str(m.get("content", ""))))
                summary = summary_source[: min(settings.memory_summary_chars, 240)]
                memory_context = f"Older summary: {summary}\nRecent turns:\n{tail_text}"[: 700]
            else:
                memory_context = tail_text[: 700]

        retrieval_started = perf_counter()
        retrieval = retrieval_service.retrieve_documents(question, top_k=max(top_k, 5), methodology=methodology)
        retrieval_latency_ms = (perf_counter() - retrieval_started) * 1000.0
        stage_latencies["retrieve_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
        stage_started = perf_counter()
        chunks = [c for c in retrieval.chunks if not _looks_garbled(c.text)]
        # Compat mode can run with deterministic fallback answers (no LLM); in that mode,
        # prefer lexical-first ordering so direct factoid queries pick the expected source.
        if not settings.effective_use_llm_answer(methodology):
            chunks = sorted(
                chunks,
                key=lambda c: (float(c.lexical_score), float(c.score), float(c.semantic_score)),
                reverse=True,
            )
        doc_relevance_score = max_chunk_content_overlap(question, chunks) if chunks else 0.0
        out_of_scope = bool(
            settings.enable_compat_relevance_gate
            and chunks
            and doc_relevance_score < settings.compat_min_content_term_overlap
            and not _is_broad_explainer_prompt(question)
        )
        if out_of_scope:
            conversation_store.add_message(conversation_id, "user", question)
            conversation_store.add_message(conversation_id, "assistant", settings.compat_out_of_scope_message)
            log_event(
                "compat_ask_out_of_scope",
                user_id=user_id,
                overlap=doc_relevance_score,
                threshold=settings.compat_min_content_term_overlap,
            )
            refusal_payload = {
                "answer": settings.compat_out_of_scope_message,
                "methodology": methodology,
                "latency_ms": round((perf_counter() - started) * 1000.0, 2),
                "retrieval_latency_ms": round(retrieval_latency_ms, 2),
                "query_language": target_lang,
                "response_language": target_lang,
                "response_language_name": language_meta["language_name"],
                "response_script": language_meta["script"],
                "response_language_instruction": language_meta["instruction"],
                "response_language_reason": language_meta["reason"],
                "results": [
                    {
                        "text": c.text,
                        "score": c.score,
                        "semantic_score": c.semantic_score,
                        "hype_score": c.hype_score,
                        "lexical_score": c.lexical_score,
                        "metadata": {"source": c.source, "page": c.page, "chunk_id": c.metadata.get("chunk_id")},
                    }
                    for c in chunks[:top_k]
                ],
                "original_query": None,
                "query_contextualized": bool(memory_context),
                "final_query": question,
                "doc_relevance_score": doc_relevance_score,
                "out_of_scope": True,
                "faithfulness_score": 0.0,
                "usefulness_score": 0.0,
                "overall_confidence": 0.2,
                "confidence_badge": "low",
                "reliability_passed": False,
                "citation_passed": False,
                "drift_score": 1.0,
                "judge": {
                    "retrieval": {"relevance": max(doc_relevance_score, 0.0), "coverage": 0.0, "noise": 1.0},
                    "generation": {"faithfulness": 0.0, "completeness": 0.0, "language_adherence": 1.0},
                    "overall_score": 0.2,
                    "verdict": "fail",
                    "notes": "insufficient_retrieval_context",
                    "consensus_meta": {"judges": 0, "providers": [], "scores": [], "disagreement": 0.0},
                },
                "grounding": {"support_ratio": 0.0, "supported_sentences": 0, "total_sentences": 0},
                "citations": {"claim_support_ratio": 0.0, "is_valid": False},
                "citations_used": [],
                "citation_map": {},
                "hype": {},
                "trace": {
                    "methodology": methodology,
                    "latency_ms": round((perf_counter() - started) * 1000.0, 2),
                    "retrieval_latency_ms": round(retrieval_latency_ms, 2),
                    "stage_latencies_ms": stage_latencies,
                },
                "target_language": target_lang,
                "conversation_id": conversation_id,
                "sources": [{"source": c.source, "score": c.score, "text": c.text[:240]} for c in chunks[:top_k]],
            }
            try:
                EvalLogger().write(
                    {
                        "query": question,
                        "intent": "qa",
                        "route": {"mode": "documents"},
                        "routed_top_k": top_k,
                        "retrieved_count": len(chunks),
                        "response_language": target_lang,
                        "confidence": 0.2,
                        "self_rag": {"faithfulness": 0.0, "usefulness": 0.0},
                        "judge": refusal_payload["judge"],
                        "judge_consensus": refusal_payload["judge"]["consensus_meta"],
                        "grounding": refusal_payload["grounding"],
                        "citations": refusal_payload["citations"],
                        "refused": True,
                        "refusal_reason": "insufficient_retrieval_context",
                    }
                )
            except Exception:
                pass
            return refusal_payload

        generated = generation_service.generate(
            question,
            chunks,
            target_lang,
            constraints=ConstraintSpec(min_word_count=5, max_word_count=800),
            memory_context=memory_context,
            methodology=methodology,
            llm_provider=llm_provider,
        )
        # Strict evidence policy: if first pass is unsupported, optionally run one bounded retry
        # with memory disabled and a stricter instruction suffix.
        if (
            settings.strict_uploaded_corpus_evidence
            and settings.citation_autoregen_once_on_fail
            and not generated["citation"].passed
        ):
            strict_retry_query = (
                f"{question}\n\n"
                "Instruction: answer ONLY using uploaded context chunks as evidence. "
                "If support is insufficient, state that briefly."
            )
            regenerated = generation_service.generate(
                strict_retry_query,
                chunks,
                target_lang,
                constraints=ConstraintSpec(min_word_count=5, max_word_count=800),
                memory_context="",
                methodology=methodology,
                llm_provider=llm_provider,
            )
            if regenerated["citation"].faithfulness_score >= generated["citation"].faithfulness_score:
                generated = regenerated
        stage_latencies["generation_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
        stage_started = perf_counter()

        if settings.strict_uploaded_corpus_evidence and settings.hard_refuse_on_citation_fail and not generated["citation"].passed:
            refusal_message = settings.citation_fail_refusal_message
            conversation_store.add_message(conversation_id, "user", question)
            conversation_store.add_message(conversation_id, "assistant", refusal_message)
            refusal_payload = {
                "answer": refusal_message,
                "methodology": methodology,
                "latency_ms": round((perf_counter() - started) * 1000.0, 2),
                "retrieval_latency_ms": round(retrieval_latency_ms, 2),
                "query_language": target_lang,
                "response_language": target_lang,
                "response_language_name": language_meta["language_name"],
                "response_script": language_meta["script"],
                "response_language_instruction": language_meta["instruction"],
                "response_language_reason": language_meta["reason"],
                "results": [
                    {
                        "text": c.text,
                        "score": c.score,
                        "semantic_score": c.semantic_score,
                        "hype_score": c.hype_score,
                        "lexical_score": c.lexical_score,
                        "metadata": {"source": c.source, "page": c.page, "chunk_id": c.metadata.get("chunk_id")},
                    }
                    for c in chunks[:top_k]
                ],
                "original_query": None,
                "query_contextualized": bool(memory_context),
                "final_query": question,
                "doc_relevance_score": doc_relevance_score,
                "out_of_scope": True,
                "faithfulness_score": float(generated["citation"].faithfulness_score),
                "usefulness_score": 0.0,
                "overall_confidence": 0.2,
                "confidence_badge": "low",
                "reliability_passed": generated["reliability"].passed,
                "citation_passed": False,
                "drift_score": generated["localization"].drift_score,
                "judge": {
                    "retrieval": {"relevance": max(doc_relevance_score, 0.0), "coverage": 0.0, "noise": 1.0},
                    "generation": {"faithfulness": float(generated["citation"].faithfulness_score), "completeness": 0.0, "language_adherence": 1.0},
                    "overall_score": 0.2,
                    "verdict": "fail",
                    "notes": "citation_not_verified",
                    "consensus_meta": {"judges": 0, "providers": [], "scores": [], "disagreement": 0.0},
                },
                "grounding": {"support_ratio": float(generated["citation"].faithfulness_score), "supported_sentences": 0, "total_sentences": 0},
                "citations": {"claim_support_ratio": float(generated["citation"].faithfulness_score), "is_valid": False},
                "citations_used": [],
                "citation_map": {},
                "hype": {},
                "trace": {
                    "methodology": methodology,
                    "latency_ms": round((perf_counter() - started) * 1000.0, 2),
                    "retrieval_latency_ms": round(retrieval_latency_ms, 2),
                    "stage_latencies_ms": stage_latencies,
                },
                "target_language": target_lang,
                "conversation_id": conversation_id,
                "sources": [{"source": c.source, "score": c.score, "text": c.text[:240]} for c in chunks[:top_k]],
            }
            try:
                EvalLogger().write(
                    {
                        "query": question,
                        "intent": "qa",
                        "route": {"mode": "documents"},
                        "routed_top_k": top_k,
                        "retrieved_count": len(chunks),
                        "response_language": target_lang,
                        "confidence": 0.2,
                        "self_rag": {
                            "faithfulness": float(generated["citation"].faithfulness_score),
                            "usefulness": 0.0,
                        },
                        "judge": refusal_payload["judge"],
                        "judge_consensus": refusal_payload["judge"]["consensus_meta"],
                        "grounding": refusal_payload["grounding"],
                        "citations": refusal_payload["citations"],
                        "refused": True,
                        "refusal_reason": "citation_not_verified",
                    }
                )
            except Exception:
                pass
            return refusal_payload
        faithfulness_score = float(generated["citation"].faithfulness_score)
        usefulness_score = 1.0 if generated["reliability"].passed else 0.5
        grounding_support_ratio = faithfulness_score
        judge_result = {
            "retrieval": {"relevance": max(doc_relevance_score, 0.0), "coverage": max(doc_relevance_score, 0.0), "noise": 0.7},
            "generation": {
                "faithfulness": faithfulness_score,
                "completeness": usefulness_score,
                "language_adherence": 1.0 if generated["localization"].passed else 0.5,
            },
            "overall_score": (faithfulness_score + usefulness_score + max(doc_relevance_score, 0.0)) / 3.0,
            "verdict": "pass" if generated["citation"].passed and generated["reliability"].passed else "caution",
            "notes": "heuristic_judge",
            "consensus_meta": {"judges": 1, "providers": [], "scores": [], "disagreement": 0.0},
        }
        if settings.enable_llm_judge:
            context_preview = "\n\n".join(c.text[:500] for c in chunks[:3])
            judge_result = JudgeConsensus(provider_hint=llm_provider).evaluate(
                query=question,
                answer=generated["answer"],
                context_preview=context_preview,
            )
        judge_weighted_confidence = (
            0.4 * float(judge_result.get("overall_score", 0.5))
            + 0.35 * faithfulness_score
            + 0.25 * usefulness_score
        )

        # Persist turns for chat-history behavior in compat mode.
        conversation_store.add_message(conversation_id, "user", question)
        conversation_store.add_message(conversation_id, "assistant", generated["answer"])

        citation_map = {
            f"C{i + 1}": {
                "source": c.source,
                "text": c.text[:700],
                "score": c.score,
            }
            for i, c in enumerate(chunks[:top_k])
        }
        citations_used = list(citation_map.keys())

        log_event(
            "compat_ask_completed",
            user_id=user_id,
            methodology=methodology,
            top_k=top_k,
            chunks=len(chunks),
            citation_passed=generated["citation"].passed,
            reliability_passed=generated["reliability"].passed,
        )
        latency_ms = (perf_counter() - started) * 1000.0
        metrics_store.record(
            no_info=False,
            reliability_passed=generated["reliability"].passed,
            citation_passed=generated["citation"].passed,
            drift_score=generated["localization"].drift_score,
            latency_ms=latency_ms,
            localization_retries=generated["localization"].retries,
            used_citation_fallback=not generated["citation"].passed,
            methodology=methodology,
            retrieval_latency_ms=retrieval_latency_ms,
        )

        overall_confidence, confidence_badge = _compat_confidence(
            citation_passed=generated["citation"].passed,
            reliability_passed=generated["reliability"].passed,
        )
        if settings.enable_llm_judge:
            overall_confidence = max(0.0, min(1.0, judge_weighted_confidence))
            if overall_confidence >= 0.8:
                confidence_badge = "high"
            elif overall_confidence >= 0.6:
                confidence_badge = "medium"
            else:
                confidence_badge = "low"
        response = {
            "answer": generated["answer"],
            "methodology": methodology,
            "latency_ms": round(latency_ms, 2),
            "retrieval_latency_ms": round(retrieval_latency_ms, 2),
            "query_language": target_lang,
            "response_language": target_lang,
            "response_language_name": language_meta["language_name"],
            "response_script": language_meta["script"],
            "response_language_instruction": language_meta["instruction"],
            "response_language_reason": language_meta["reason"],
            "results": [
                {
                    "text": c.text,
                    "score": c.score,
                    "semantic_score": c.semantic_score,
                    "hype_score": c.hype_score,
                    "lexical_score": c.lexical_score,
                    "metadata": {"source": c.source, "page": c.page, "chunk_id": c.metadata.get("chunk_id")},
                }
                for c in chunks[:top_k]
            ],
            "original_query": None,
            "query_contextualized": bool(memory_context),
            "final_query": question,
            "doc_relevance_score": doc_relevance_score,
            "out_of_scope": False,
            "faithfulness_score": faithfulness_score,
            "usefulness_score": usefulness_score,
            "overall_confidence": overall_confidence,
            "confidence_badge": confidence_badge,
            "reliability_passed": generated["reliability"].passed,
            "citation_passed": generated["citation"].passed,
            "drift_score": generated["localization"].drift_score,
            "judge": judge_result,
            "grounding": {
                "support_ratio": grounding_support_ratio,
                "supported_sentences": 0,
                "total_sentences": 0,
            },
            "citations": {
                "claim_support_ratio": faithfulness_score,
                "is_valid": generated["citation"].passed,
            },
            "citations_used": citations_used,
            "citation_map": citation_map,
            "hype": {},
            "trace": {
                "methodology": methodology,
                "latency_ms": round(latency_ms, 2),
                "retrieval_latency_ms": round(retrieval_latency_ms, 2),
                "stage_latencies_ms": stage_latencies,
            },
            "target_language": target_lang,
            "conversation_id": conversation_id,
            "sources": [{"source": c.source, "score": c.score, "text": c.text[:240]} for c in chunks[:top_k]],
        }
        if settings.enable_ask_debug_metadata:
            response["debug"] = generated.get("debug", {})
        stage_latencies["response_build_ms"] = round((perf_counter() - stage_started) * 1000.0, 2)
        response["trace"]["stage_latencies_ms"] = stage_latencies
        try:
            EvalLogger().write(
                {
                    "query": question,
                    "intent": "qa",
                    "route": {"mode": "documents"},
                    "routed_top_k": top_k,
                    "retrieved_count": len(chunks),
                    "response_language": target_lang,
                    "confidence": float(overall_confidence),
                    "self_rag": {
                        "faithfulness": faithfulness_score,
                        "usefulness": usefulness_score,
                    },
                    "judge": judge_result,
                    "judge_consensus": judge_result.get("consensus_meta", {}),
                    "grounding": response["grounding"],
                    "citations": response["citations"],
                    "refused": False,
                    "refusal_reason": "",
                }
            )
        except Exception:
            pass
        return response


@router.get("/status")
def status() -> dict:
    return {"ok": True}


@router.get("/config")
def config() -> dict:
    return {"active_index_name": "hype_index"}


@router.post("/reset")
def reset() -> dict:
    vector_store.clear()
    lexical_store.clear()
    hype_store.clear()
    conversation_store.clear()
    metrics_store.reset()
    log_event("compat_reset_completed")
    return {"ok": True, "message": "Corpus, conversations, and metrics cleared."}

