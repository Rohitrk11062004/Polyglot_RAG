from __future__ import annotations

from contextlib import contextmanager
from typing import Any
from uuid import UUID

from src.core.logger import log_event
from src.core.settings import settings

try:
    from langsmith import Client  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    Client = None  # type: ignore

_client: Any | None = None


def _get_client() -> Any | None:
    global _client
    if _client is not None:
        return _client
    if not settings.enable_langsmith:
        return None
    if Client is None:
        log_event("langsmith_disabled", reason="package_not_installed")
        return None
    if not settings.langsmith_api_key:
        log_event("langsmith_disabled", reason="missing_api_key")
        return None
    try:
        kwargs: dict[str, Any] = {"api_key": settings.langsmith_api_key}
        if settings.langsmith_endpoint:
            kwargs["api_url"] = settings.langsmith_endpoint
        _client = Client(**kwargs)
        return _client
    except Exception as e:  # pragma: no cover - network/config dependent
        log_event("langsmith_init_failed", error=str(e))
        return None


@contextmanager
def ls_span(name: str, inputs: dict[str, Any] | None = None, metadata: dict[str, Any] | None = None):
    client = _get_client()
    if client is None:
        yield
        return

    run: Any | None = None
    try:
        run = client.create_run(
            name=name,
            run_type="chain",
            inputs=inputs or {},
            project_name=settings.langsmith_project,
            tags=[t.strip() for t in settings.langsmith_tags.split(",") if t.strip()],
            extra={"metadata": metadata or {}},
        )
    except Exception as e:  # pragma: no cover - external service dependent
        log_event("langsmith_create_run_failed", run_name=name, error=str(e))
        run = None

    try:
        yield
        if run is not None:
            client.update_run(_run_id(run), outputs={"status": "ok"})
    except Exception as e:
        if run is not None:
            try:
                client.update_run(_run_id(run), error=str(e), outputs={"status": "error"})
            except Exception:
                pass
        raise


def _run_id(run: Any) -> str:
    run_id = getattr(run, "id", None) or (run.get("id") if isinstance(run, dict) else None)
    if isinstance(run_id, UUID):
        return str(run_id)
    return str(run_id)
