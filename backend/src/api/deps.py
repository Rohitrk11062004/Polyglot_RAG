from src.features.generation.service import GenerationService
from src.features.generation.hype_generator import HyPEGenerator
from src.features.ingestion.pipeline import IngestionPipeline
from src.features.retrieval.service import RetrievalService
from src.features.web_rag.loader import WebLoader
from src.infra.conversation_store import ConversationStore
from src.infra.hype_store import HyPEVectorStore
from src.infra.lexical_store import InMemoryLexicalStore
from src.infra.vector_store import InMemoryVectorStore
from src.core.settings import settings

vector_store = InMemoryVectorStore()
lexical_store = InMemoryLexicalStore()
hype_store = HyPEVectorStore()
retrieval_service = RetrievalService(vector_store=vector_store, lexical_store=lexical_store, hype_store=hype_store)
generation_service = GenerationService()
web_loader = WebLoader()
ingestion_pipeline = IngestionPipeline()
hype_generator = HyPEGenerator()
conversation_store = ConversationStore()


def _seed_baseline() -> None:
    """Warm vector + lexical indexes only. No LLM: HyPE question generation runs only when indexing with methodology=hype."""
    seed_chunks = ingestion_pipeline.ingest_text(
        "HyPE retrieval uses semantic and lexical signals for robust ranking.",
        source="seed_doc.txt",
    )
    vector_store.add(seed_chunks)
    lexical_store.add(seed_chunks)


if not settings.clear_corpus_on_startup:
    _seed_baseline()

