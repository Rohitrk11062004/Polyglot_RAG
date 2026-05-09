"""Web RAG HTTP layer: /query with transient HyPE over fetched pages."""

from src.api.web_rag.router import router as query_router

__all__ = ["query_router"]
