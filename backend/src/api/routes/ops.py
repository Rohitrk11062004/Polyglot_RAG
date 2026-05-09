from fastapi import APIRouter

from src.api.deps import hype_store, lexical_store, vector_store

router = APIRouter(prefix="/ops", tags=["ops"])


@router.get("/index/integrity")
def index_integrity() -> dict:
    vector = vector_store.integrity_status()
    hype = hype_store.integrity_status()
    lexical = lexical_store.integrity_status()
    return {
        "vector": vector,
        "hype": hype,
        "lexical": lexical,
        "healthy": bool(vector["healthy"] and hype["healthy"] and lexical["healthy"]),
    }

