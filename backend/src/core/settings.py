from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "HyPE Backend"
    app_env: str = "dev"
    cors_allow_origins: str = "*"
    log_level: str = "INFO"
    enable_console_logging: bool = True
    enable_request_logging: bool = True
    enable_llm_logging: bool = True
    enable_ask_debug_metadata: bool = False
    # Compat /upload + /ask: reject questions with too little token overlap vs retrieved chunks (uploaded docs).
    enable_compat_relevance_gate: bool = True
    compat_min_content_term_overlap: float = 0.15
    compat_out_of_scope_message: str = (
        "This question does not appear to match your uploaded documents. "
        "Try rephrasing using terms from the files, or upload sources that cover this topic."
    )
    # Strict document-grounded answer policy for /ask (upload+search)
    strict_uploaded_corpus_evidence: bool = True
    citation_autoregen_once_on_fail: bool = True
    hard_refuse_on_citation_fail: bool = False
    citation_fail_refusal_message: str = (
        "I could not verify enough support in your uploaded corpus for a reliable answer. "
        "Please ask a narrower question or upload more relevant files."
    )
    # If enabled, memory is only used for explicit short follow-ups, not standalone factual QA prompts.
    disable_memory_for_factual_qa: bool = True
    enable_file_logging: bool = True
    log_payload_preview_chars: int = 1200
    log_http_file_path: str = "data/logs/http.jsonl"
    log_llm_file_path: str = "data/logs/llm.jsonl"
    log_web_file_path: str = "data/logs/web.jsonl"
    enable_langsmith: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "hype-backend"
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_tags: str = "hype,backend"
    llm_provider: str = "groq"  # groq | openrouter
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    groq_chat_model: str = "llama-3.1-8b-instant"
    openrouter_chat_model: str = "openai/gpt-4o-mini"
    llm_timeout_seconds: int = 30
    llm_retry_attempts: int = 4
    llm_retry_backoff_seconds: float = 1.0
    llm_retry_max_wait_seconds: float = 16.0
    enable_llm_prompt_cache: bool = True
    llm_prompt_cache_ttl_seconds: int = 300
    llm_prompt_cache_max_entries: int = 512
    use_llm_rerank: bool = False
    use_llm_answer: bool = True
    # If False (default), methodology=baseline skips the RAG LLM and uses the same extractive path as use_llm_answer=False.
    # Set True to compare baseline retrieval vs HyPE while keeping the same generative model.
    baseline_use_llm_for_answer: bool = False

    def effective_use_llm_answer(self, methodology: str | None = None) -> bool:
        if not self.use_llm_answer:
            return False
        m = (methodology or "hype").strip().lower()
        if m == "baseline" and not self.baseline_use_llm_for_answer:
            return False
        return True
    # Image upload indexing: vision LLM (Groq or OpenRouter) — required for diagrams/screenshots as PNG/JPEG.
    enable_image_vision_indexing: bool = True
    image_vision_max_bytes: int = 3_500_000
    groq_vision_model: str = "meta-llama/llama-4-scout-17b-16e-instruct"
    openrouter_vision_model: str = "openai/gpt-4o-mini"
    hype_questions_per_chunk: int = 5
    hype_llm_min_interval_seconds: float = 0.35
    # HyPE generation parallelism (chunk-level). Default 2 for safety; will auto-reduce on rate limit.
    hype_parallelism: int = 2
    hype_parallelism_min: int = 1
    hype_rate_limit_cooldown_seconds: int = 30
    hype_prompt_max_chunk_chars: int = 3500
    hype_chunk_min_chars: int = 48
    answer_max_context_chars: int = 9000
    prompt_max_context_chars: int = 9000
    prompt_max_context_chunks: int = 8
    # Default answer length policy (applies when user did not request explicit constraints).
    # Kept moderate to reduce "shortcut" answers while avoiding runaway verbosity.
    default_answer_min_word_count: int = 80
    default_answer_max_word_count: int = 700
    memory_last_turns: int = 8
    memory_summary_chars: int = 800
    localization_drift_use_embedding: bool = False
    localization_embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    retrieval_embedding_model: str = "BAAI/bge-m3"
    retrieval_embedding_batch_size: int = 32
    enable_query_embedding_cache: bool = True
    query_embedding_cache_ttl_seconds: int = 900
    query_embedding_cache_max_entries: int = 2048

    semantic_score_weight: float = 0.45
    hype_score_weight: float = 0.35
    lexical_score_weight: float = 0.20
    top_k: int = 10
    lexical_top_k: int = 20
    hype_query_top_k: int = 12
    vector_index_path: str = "backend/data/faiss_index/index.faiss"
    vector_metadata_path: str = "backend/data/faiss_index/metadata.json"
    lexical_db_path: str = "backend/data/faiss_index/lexical_index.db"
    hype_index_path: str = "backend/data/faiss_index/hype_index.faiss"
    hype_metadata_path: str = "backend/data/faiss_index/hype_metadata.json"

    enable_web_rag: bool = True
    # Per-query transient HyPE index over fetched web chunks (no disk write).
    enable_web_hype_retrieval: bool = True
    # Cap HyPE LLM calls per web query (each chunk can trigger generate_for_chunk).
    web_hype_max_chunks: int = 4
    web_rag_max_sources: int = 8
    web_rag_fetch_timeout: int = 8
    web_rag_token_budget: int = 12000
    web_rag_min_content_ratio: float = 0.08
    # If ratio vs raw HTML fails, still accept pages with this much clean extracted text.
    web_rag_min_extracted_chars: int = 200
    web_rag_fuse_max_web_fraction: float = 0.4
    web_rag_query_cache_ttl_seconds: int = 300
    web_rag_query_cache_max_entries: int = 128
    ddg_max_results: int = 10
    bing_api_key: str = ""
    # Web discovery order: Serper (if set) → DuckDuckGo → Bing (if key) → Wikipedia. Default "none" skips Serper.
    # primary_search_api: str = "none"
    primary_search_api: str = "serper"  # "none" | "serper"
    primary_search_api_key: str = ""

    enable_reliability_engine: bool = True
    reliability_max_retries: int = 4
    reliability_compliance_target: float = 0.90
    reliability_log_path: str = "backend/data/processed/reliability.jsonl"
    eval_log_path: str = "backend/data/processed/rag_eval_log.jsonl"
    eval_json_path: str = "backend/data/processed/rag_eval_log.json"
    conversation_db_path: str = "backend/data/processed/conversations.db"
    # Wipe persisted FAISS + lexical + HyPE indexes, conversation DB rows, and in-memory metrics on each process start.
    # Set CLEAR_CORPUS_ON_STARTUP=false to keep restart-safe loading from disk (and optional seed doc).
    clear_corpus_on_startup: bool = True

    enable_citation_verifier: bool = True
    citation_faithfulness_threshold: float = 0.75

    langgraph_enable_query_expansion: bool = True
    langgraph_expansion_variants: int = 3
    langgraph_initial_top_k: int = 20
    langgraph_fusion_rrf_k: int = 60
    langgraph_max_chunks_per_source: int = 3
    langgraph_final_top_k: int = 5

    enable_canonical_translate: bool = True
    localization_drift_threshold: float = 0.82
    localization_drift_threshold_hi: float = 0.82
    localization_drift_threshold_ta: float = 0.80
    localization_drift_threshold_es: float = 0.84
    localization_retry_limit: int = 1
    transient_hype_cache_ttl_seconds: int = 900
    transient_hype_cache_max_entries: int = 512

    # SLO guidance values for /metrics consumers
    slo_latency_p95_ms: int = 2000
    slo_error_rate_max: float = 0.05
    slo_reliability_pass_min: float = 0.90
    slo_citation_pass_min: float = 0.70
    metrics_json_path: str = "backend/data/processed/metrics.json"

    # LLM judge + consensus
    enable_llm_judge: bool = True
    enable_judge_consensus: bool = True
    judge_consensus_count: int = 2
    judge_max_disagreement: float = 0.35


settings = Settings()

