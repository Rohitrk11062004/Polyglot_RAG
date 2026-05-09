from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import Response
from time import perf_counter
from uuid import uuid4

from src.api.routes.index import router as index_router
from src.api.routes.metrics import router as metrics_router
from src.api.routes.retrieval import router as retrieval_router
from src.api.routes.workers import router as workers_router
from src.api.routes.chat import router as chat_router
from src.api.routes.ops import router as ops_router
from src.api.upload_search import compat_router
from src.api.web_rag.router import router as query_router
from src.core.settings import settings
from src.core.logger import http_body_log_preview, log_event


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.clear_corpus_on_startup:
        from src.api.deps import conversation_store, hype_store, lexical_store, vector_store
        from src.core.metrics import metrics_store

        vector_store.clear()
        lexical_store.clear()
        hype_store.clear()
        conversation_store.clear()
        metrics_store.reset()
        log_event("startup_corpus_cleared", cleared=True)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
allowed_origins = [o.strip() for o in settings.cors_allow_origins.split(",")] if settings.cors_allow_origins else ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next) -> Response:
    started = perf_counter()
    request_id = str(uuid4())
    request.state.request_id = request_id
    body_bytes = await request.body()
    preview = http_body_log_preview(
        request.headers.get("content-type"),
        body_bytes,
        settings.log_payload_preview_chars,
    )
    if settings.enable_request_logging:
        log_event(
            "http_request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            query=str(request.url.query),
            body_preview=preview,
            client=request.client.host if request.client else None,
        )

    try:
        response = await call_next(request)
    except Exception as e:
        latency_ms = (perf_counter() - started) * 1000.0
        if settings.enable_request_logging:
            log_event(
                "http_exception",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                query=str(request.url.query),
                latency_ms=round(latency_ms, 2),
                error=str(e),
            )
        raise
    response.headers["X-Request-ID"] = request_id
    latency_ms = (perf_counter() - started) * 1000.0
    if settings.enable_request_logging:
        log_event(
            "http_response",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            latency_ms=round(latency_ms, 2),
        )
    return response
app.include_router(query_router)
app.include_router(retrieval_router)
app.include_router(index_router)
app.include_router(metrics_router)
app.include_router(workers_router)
app.include_router(chat_router)
app.include_router(ops_router)
app.include_router(compat_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    import os

    import uvicorn

    PORT = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=PORT)

