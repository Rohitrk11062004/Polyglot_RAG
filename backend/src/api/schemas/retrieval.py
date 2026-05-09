from pydantic import BaseModel


class RetrievalSmokeRequest(BaseModel):
    query: str
    top_k: int = 5


class RetrievalItem(BaseModel):
    source: str
    score: float
    text: str


class RetrievalSmokeResponse(BaseModel):
    count: int
    items: list[RetrievalItem]

