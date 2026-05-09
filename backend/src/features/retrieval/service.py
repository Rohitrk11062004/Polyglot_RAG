from __future__ import annotations

from src.core.contracts import Chunk, RetrievalResult
from src.core.langsmith import ls_span
from src.core.settings import settings
from src.features.generation.llm_client import LLMClient
from src.features.retrieval.fusion import llm_rerank, merge_scores, normalize_scores
from src.features.retrieval.methodologies import resolve_methodology
from src.infra.hype_store import HyPEVectorStore
from src.infra.lexical_store import InMemoryLexicalStore
from src.infra.vector_store import InMemoryVectorStore


class RetrievalService:
    def __init__(
        self,
        vector_store: InMemoryVectorStore,
        lexical_store: InMemoryLexicalStore,
        hype_store: HyPEVectorStore,
    ) -> None:
        self.vector_store = vector_store
        self.lexical_store = lexical_store
        self.hype_store = hype_store
        self.llm = LLMClient()

    def retrieve_documents(
        self, query: str, top_k: int | None = None, methodology: str | None = None
    ) -> RetrievalResult:
        with ls_span(
            "retrieval.retrieve_documents",
            inputs={"query": query, "top_k": top_k, "methodology": methodology},
            metadata={"component": "retrieval"},
        ):
            k = top_k or settings.top_k
            method = resolve_methodology(methodology)
            semantic_query = method.semantic_query_for_dense(query, self.llm)
            semantic_hits = self.vector_store.search(semantic_query, k * 2)
            lexical_hits = self.lexical_store.search(query, max(k * 2, settings.lexical_top_k))
            if method.USE_HYPE_INDEX:
                hype_hits = self.hype_store.search_hype(query, max(k * 2, settings.hype_query_top_k))
            else:
                hype_hits = []
            weights = method.fusion_weights()
            merged = merge_scores(semantic_hits, lexical_hits, hype_hits, weights)
            ranked = sorted(merged.values(), key=lambda c: c.score, reverse=True)[:k]
            if settings.use_llm_rerank:
                ranked = llm_rerank(query, ranked)
            return RetrievalResult(chunks=ranked, no_info=False)

    def fuse_and_rerank(self, doc_chunks: list[Chunk], web_chunks: list[Chunk], top_k: int | None = None) -> list[Chunk]:
        k = top_k or settings.top_k
        normalized_docs = normalize_scores(doc_chunks)
        normalized_web = normalize_scores(web_chunks)
        max_web = max(1, int(k * settings.web_rag_fuse_max_web_fraction))
        normalized_web = sorted(normalized_web, key=lambda c: c.score, reverse=True)[:max_web]
        fused = sorted(normalized_docs + normalized_web, key=lambda c: c.score, reverse=True)
        return fused[:k]
