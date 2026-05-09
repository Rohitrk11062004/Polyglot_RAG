from fastapi import APIRouter

from src.core.metrics import metrics_store
from src.core.settings import settings
from src.utils.eval_dashboard import EvalDashboard

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("")
def get_metrics() -> dict:
    snap = metrics_store.snapshot()
    snap["slo_targets"] = {
        "latency_p95_ms": settings.slo_latency_p95_ms,
        "error_rate_max": settings.slo_error_rate_max,
        "reliability_pass_min": settings.slo_reliability_pass_min,
        "citation_pass_min": settings.slo_citation_pass_min,
    }
    return snap


@router.get("/eval")
def get_eval_metrics() -> dict:
    dashboard = EvalDashboard()
    records = dashboard.read_logs()
    return {
        "summary": dashboard.summary(records),
        "records_count": len(records),
    }

