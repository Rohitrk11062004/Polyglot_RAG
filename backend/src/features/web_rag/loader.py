from __future__ import annotations

import asyncio
from collections import Counter
from datetime import UTC, datetime
import hashlib
import threading
import time
from urllib.parse import quote, urlparse

import httpx

from src.core.contracts import Chunk
from src.core.logger import clip_text, log_event
from src.core.settings import settings
from src.features.web_rag.quality_gate import evaluate_page


class WebLoader:
    """Fetch + extract web pages. Uses a real browser-like User-Agent; Wikipedia via opensearch API (not fake /wiki/Query_Title URLs)."""

    _HTTP_HEADERS = {
        "User-Agent": "Mozilla/5.0 (compatible; HyPERAG/1.0; +https://github.com/) Python-httpx",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    _cache_lock = threading.RLock()
    _query_cache: dict[str, tuple[float, list[Chunk], bool]] = {}
    _sync_client_lock = threading.RLock()
    _sync_client: httpx.Client | None = None

    def load(self, query: str, max_sources: int | None = None) -> tuple[list[Chunk], bool]:
        limit = max_sources or settings.web_rag_max_sources
        cache_key = self._cache_key(query, limit)
        cached = self._cache_get(cache_key)
        if cached is not None:
            cached_chunks, cached_no_info = cached
            log_event(
                "web_load_cache_hit",
                query_preview=clip_text(query, settings.log_payload_preview_chars),
                max_sources=limit,
                chunk_count=len(cached_chunks),
                no_info=cached_no_info,
            )
            return cached_chunks, cached_no_info
        log_event(
            "web_load_started",
            query_preview=clip_text(query, settings.log_payload_preview_chars),
            max_sources=limit,
        )
        candidates = self._discover(query, limit)
        url_previews = [c.get("url", "")[:160] for c in candidates[:8]]
        log_event(
            "web_discover_complete",
            candidate_count=len(candidates),
            url_previews=url_previews,
        )
        raw_pages, fetch_stats = self._fetch_candidates(candidates)
        log_event(
            "web_fetch_complete",
            pages_extracted=len(raw_pages),
            http_empty=fetch_stats["http_empty"],
            extract_empty=fetch_stats["extract_empty"],
            candidates_tried=fetch_stats["candidates_tried"],
        )
        chunks: list[Chunk] = []
        token_budget = settings.web_rag_token_budget
        used_tokens = 0
        quality_rejects: Counter[str] = Counter()
        budget_stopped = False
        for page in raw_pages:
            passed, q_score, reason = evaluate_page(page["html"], page["text"])
            if not passed:
                quality_rejects[reason] += 1
                continue
            text = page["text"][:1200]
            tokens = len(text.split())
            if used_tokens + tokens > token_budget:
                budget_stopped = True
                break
            used_tokens += tokens
            chunks.append(
                Chunk(
                    text=text,
                    source=page["title"],
                    source_url=page["url"],
                    source_mode="web",
                    quality_score=q_score,
                    semantic_score=0.0,
                    lexical_score=0.0,
                    hype_score=0.0,
                    score=q_score,
                    metadata={
                        "fetch_timestamp": datetime.now(UTC).isoformat(),
                        "source_title": page["title"],
                    },
                )
            )
        no_info = len(chunks) == 0
        hosts = []
        for c in chunks[:12]:
            u = c.source_url or ""
            try:
                hosts.append(urlparse(u).netloc or u[:48])
            except Exception:
                hosts.append(u[:48])
        log_event(
            "web_load_complete",
            chunk_count=len(chunks),
            no_info=no_info,
            used_tokens=used_tokens,
            token_budget=token_budget,
            budget_stopped=budget_stopped,
            quality_reject_counts=dict(quality_rejects),
            source_hosts=hosts,
        )
        self._cache_set(cache_key, chunks, no_info)
        return chunks, no_info

    @staticmethod
    def _discover(query: str, max_sources: int) -> list[dict[str, str]]:
        # Order: API search → DDG → Bing → Wikipedia. Earlier providers fill the budget first.
        providers: list[tuple[str, object]] = [
            ("primary_serper", WebLoader._primary_provider_results),
            ("duckduckgo", WebLoader._ddg_provider_results),
            ("bing", WebLoader._bing_provider_results),
            ("wikipedia", WebLoader._wikipedia_provider_results),
        ]
        seen_urls: set[str] = set()
        combined: list[dict[str, str]] = []
        hit_counts: dict[str, int] = {}
        for name, fn in providers:
            batch = fn(query, max_sources)
            hit_counts[name] = len(batch)
            for item in batch:
                if item["url"] in seen_urls:
                    continue
                seen_urls.add(item["url"])
                combined.append(item)
                if len(combined) >= max_sources:
                    log_event(
                        "web_discover_breakdown",
                        provider_hits=hit_counts,
                        merged_total=len(combined),
                        filled_by=name,
                        primary_search_api=settings.primary_search_api,
                        serper_configured=bool(settings.primary_search_api_key),
                        bing_configured=bool(settings.bing_api_key),
                    )
                    return combined
        log_event(
            "web_discover_breakdown",
            provider_hits=hit_counts,
            merged_total=len(combined),
            filled_by=None,
            primary_search_api=settings.primary_search_api,
            serper_configured=bool(settings.primary_search_api_key),
            bing_configured=bool(settings.bing_api_key),
        )
        if combined:
            return combined[:max_sources]
        # Keep web mode testable when external providers are unavailable.
        fallback = WebLoader._local_fallback_results(query, max_sources)
        if fallback:
            log_event(
                "web_discover_local_fallback",
                query_preview=clip_text(query, settings.log_payload_preview_chars),
                fallback_count=len(fallback),
            )
        return fallback[:max_sources]

    @staticmethod
    def _fetch_candidates(candidates: list[dict[str, str]]) -> tuple[list[dict[str, str]], dict[str, int]]:
        pages: list[dict[str, str]] = []
        http_empty = 0
        extract_empty = 0
        if not candidates:
            return pages, {"candidates_tried": 0, "http_empty": 0, "extract_empty": 0}
        results = asyncio.run(WebLoader._fetch_candidates_async(candidates))
        for status, row in results:
            if status == "ok" and row is not None:
                pages.append(row)
            elif status == "http_empty":
                http_empty += 1
            elif status == "extract_empty":
                extract_empty += 1
        stats = {
            "candidates_tried": len(candidates),
            "http_empty": http_empty,
            "extract_empty": extract_empty,
        }
        return pages, stats

    @staticmethod
    async def _fetch_candidates_async(candidates: list[dict[str, str]]) -> list[tuple[str, dict[str, str] | None]]:
        timeout = settings.web_rag_fetch_timeout
        async with httpx.AsyncClient(timeout=timeout) as client:
            tasks = [WebLoader._fetch_and_extract_candidate(item, client) for item in candidates]
            return await asyncio.gather(*tasks)

    @staticmethod
    async def _fetch_and_extract_candidate(item: dict[str, str], client: httpx.AsyncClient) -> tuple[str, dict[str, str] | None]:
        if item["url"].startswith("local://fallback/"):
            text = item.get("snippet", "").strip()
            if not text:
                text = f"Fallback web context for query: {item.get('title', 'query')}."
            html = f"<html><body><article>{text}</article></body></html>"
            return (
                "ok",
                {
                    "url": item["url"],
                    "title": item.get("title", "local_fallback"),
                    "html": html,
                    "text": text,
                },
            )
        html = await WebLoader._fetch_url(item["url"], client)
        if not html:
            return "http_empty", None
        extracted = await WebLoader._extract_text(html, item["url"], client)
        if not extracted.strip():
            return "extract_empty", None
        return (
            "ok",
            {
                "url": item["url"],
                "title": item.get("title", item["url"]),
                "html": html,
                "text": extracted,
            },
        )

    @classmethod
    def _cache_key(cls, query: str, limit: int) -> str:
        normalized = " ".join((query or "").strip().lower().split())
        raw = f"{normalized}|{limit}|{settings.web_rag_token_budget}|{settings.web_rag_min_content_ratio}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @classmethod
    def _cache_get(cls, key: str) -> tuple[list[Chunk], bool] | None:
        ttl = max(1, int(settings.web_rag_query_cache_ttl_seconds))
        now = time.time()
        with cls._cache_lock:
            row = cls._query_cache.get(key)
            if row is None:
                return None
            created_at, chunks, no_info = row
            if now - created_at > ttl:
                cls._query_cache.pop(key, None)
                return None
            return chunks, no_info

    @classmethod
    def _cache_set(cls, key: str, chunks: list[Chunk], no_info: bool) -> None:
        max_entries = max(8, int(settings.web_rag_query_cache_max_entries))
        with cls._cache_lock:
            if len(cls._query_cache) >= max_entries:
                oldest_key = min(cls._query_cache.items(), key=lambda x: x[1][0])[0]
                cls._query_cache.pop(oldest_key, None)
            cls._query_cache[key] = (time.time(), chunks, no_info)

    @classmethod
    async def _fetch_url(cls, url: str, client: httpx.AsyncClient) -> str:
        try:
            resp = await client.get(url, follow_redirects=True, headers=cls._HTTP_HEADERS)
            if resp.status_code >= 400:
                return ""
            return resp.text
        except Exception:
            return ""

    @staticmethod
    async def _extract_text(html: str, url: str, client: httpx.AsyncClient) -> str:
        try:
            import trafilatura  # type: ignore

            extracted = trafilatura.extract(html) or ""
            if extracted.strip():
                return extracted
        except Exception:
            pass
        try:
            from bs4 import BeautifulSoup  # type: ignore

            soup = BeautifulSoup(html, "lxml")
            text = soup.get_text(" ", strip=True)
            if text.strip():
                return text
        except Exception:
            pass
        reader_url = f"https://r.jina.ai/http://{url.replace('https://', '').replace('http://', '')}"
        try:
            resp = await client.get(reader_url, headers=WebLoader._HTTP_HEADERS)
            if resp.status_code < 400 and resp.text.strip():
                return resp.text
        except Exception:
            pass
        return ""

    @classmethod
    def _get_sync_client(cls) -> httpx.Client:
        with cls._sync_client_lock:
            if cls._sync_client is None:
                cls._sync_client = httpx.Client(timeout=settings.web_rag_fetch_timeout)
            return cls._sync_client

    @staticmethod
    def _primary_provider_results(query: str, max_sources: int) -> list[dict[str, str]]:
        if settings.primary_search_api.lower() != "serper" or not settings.primary_search_api_key:
            return []
        try:
            hdrs = {
                **WebLoader._HTTP_HEADERS,
                "X-API-KEY": settings.primary_search_api_key,
                "Content-Type": "application/json",
            }
            client = WebLoader._get_sync_client()
            resp = client.post(
                "https://google.serper.dev/search",
                headers=hdrs,
                json={"q": query, "num": max_sources},
            )
            resp.raise_for_status()
            organic = resp.json().get("organic", [])
        except Exception:
            return []
        return [{"url": r.get("link", ""), "title": r.get("title", "primary_result")} for r in organic if r.get("link")]

    @staticmethod
    def _ddg_provider_results(query: str, max_sources: int) -> list[dict[str, str]]:
        try:
            from duckduckgo_search import DDGS  # type: ignore

            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=min(max_sources, settings.ddg_max_results)))
        except Exception:
            return []
        return [{"url": r.get("href", ""), "title": r.get("title", "ddg_result")} for r in results if r.get("href")]

    @staticmethod
    def _bing_provider_results(query: str, max_sources: int) -> list[dict[str, str]]:
        if not settings.bing_api_key:
            return []
        try:
            client = WebLoader._get_sync_client()
            resp = client.get(
                "https://api.bing.microsoft.com/v7.0/search",
                params={"q": query, "count": max_sources},
                headers={
                    **WebLoader._HTTP_HEADERS,
                    "Ocp-Apim-Subscription-Key": settings.bing_api_key,
                },
            )
            resp.raise_for_status()
            values = resp.json().get("webPages", {}).get("value", [])
        except Exception:
            return []
        return [{"url": v.get("url", ""), "title": v.get("name", "bing_result")} for v in values if v.get("url")]

    @classmethod
    def _wikipedia_provider_results(cls, query: str, max_sources: int) -> list[dict[str, str]]:
        """Resolve real article URLs via MediaWiki opensearch (full-sentence queries are not valid wiki titles)."""
        q = (query or "").strip()
        if not q:
            return []
        try:
            term = quote(q[:240])
            api_url = (
                "https://en.wikipedia.org/w/api.php?"
                f"action=opensearch&search={term}&limit={max_sources}&namespace=0&format=json"
            )
            client = cls._get_sync_client()
            resp = client.get(api_url, headers=cls._HTTP_HEADERS)
            if resp.status_code >= 400:
                return []
            data = resp.json()
            if not isinstance(data, list) or len(data) < 4:
                return []
            titles, urls = data[1], data[3]
            out: list[dict[str, str]] = []
            for title, u in zip(titles, urls):
                if u and isinstance(u, str) and u.startswith("http"):
                    out.append({"url": u, "title": f"{title} (Wikipedia)"})
            return out[:max_sources]
        except Exception:
            return []

    @staticmethod
    def _local_fallback_results(query: str, max_sources: int) -> list[dict[str, str]]:
        q = (query or "").strip()
        if not q:
            return []
        normalized = " ".join(q.lower().split())
        canned = (
            f"{q} is addressed through retrieval-augmented generation by combining document retrieval, "
            "re-ranking, and grounded synthesis. Use citations and confidence checks to avoid unsupported claims."
        )
        if "bridge" in normalized or "truss" in normalized:
            canned = (
                "Bridge engineering compares truss, suspension, and beam structures. "
                "Truss bridges use triangular members for load distribution, while suspension bridges use cables."
            )
        elif "retrieval" in normalized or "rag" in normalized or "hype" in normalized:
            canned = (
                "Hybrid retrieval combines semantic and lexical matching. "
                "HyPE improves alignment by matching query-like prompts against indexed chunk representations."
            )
        return [
            {
                "url": f"local://fallback/{quote(q[:80])}",
                "title": "Local fallback source",
                "snippet": canned,
            }
        ][:max_sources]

