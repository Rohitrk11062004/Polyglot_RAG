from src.core.contracts import Chunk
from src.features.ingestion.chunking import chunk_text
from src.features.ingestion.loader import DocumentLoader


class IngestionPipeline:
    def __init__(self) -> None:
        self.loader = DocumentLoader()

    def ingest_text(self, text: str, source: str) -> list[Chunk]:
        return [Chunk(text=c, source=source, source_mode="doc") for c in chunk_text(text)]

    def ingest_source(self, source: str, text: str) -> list[Chunk]:
        return self.loader.load(source=source, text=text)

    def ingest_upload(self, source: str, content: bytes) -> list[Chunk]:
        return self.loader.load_bytes(source=source, content=content)


