from fastapi import APIRouter, HTTPException

from src.api.schemas.worker import IndexJobRequest, IndexJobStatusResponse, IndexJobSubmitResponse, UploadJobRequest
from src.workers.index_worker import submit_index_job, submit_upload_job
from src.workers.job_store import job_store

router = APIRouter(prefix="/workers", tags=["workers"])


@router.post("/index", response_model=IndexJobSubmitResponse)
def submit_worker_index(payload: IndexJobRequest) -> IndexJobSubmitResponse:
    job_id = submit_index_job(payload.source, payload.text, methodology=payload.methodology)
    return IndexJobSubmitResponse(job_id=job_id, status="queued")


@router.post("/upload", response_model=IndexJobSubmitResponse)
def submit_worker_upload(payload: UploadJobRequest) -> IndexJobSubmitResponse:
    files = [f.model_dump() for f in payload.files]
    job_id = submit_upload_job(
        files,
        methodology=payload.methodology,
        replace_existing=payload.replace_existing,
    )
    return IndexJobSubmitResponse(job_id=job_id, status="queued")


@router.get("/index/{job_id}", response_model=IndexJobStatusResponse)
def get_worker_index_status(job_id: str) -> IndexJobStatusResponse:
    rec = job_store.get(job_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Job not found")
    return IndexJobStatusResponse(job_id=rec.job_id, status=rec.status, result=rec.result, error=rec.error)

