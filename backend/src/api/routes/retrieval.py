from fastapi import APIRouter

from src.api.deps import retrieval_service
from src.api.schemas.retrieval import RetrievalItem, RetrievalSmokeRequest, RetrievalSmokeResponse

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


@router.post("/smoke", response_model=RetrievalSmokeResponse)
def retrieval_smoke(payload: RetrievalSmokeRequest) -> RetrievalSmokeResponse:
    result = retrieval_service.retrieve_documents(payload.query, top_k=payload.top_k)
    items = [RetrievalItem(source=c.source, score=c.score, text=c.text) for c in result.chunks]
    return RetrievalSmokeResponse(count=len(items), items=items)

