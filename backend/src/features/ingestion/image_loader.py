from src.core.contracts import Chunk
from src.features.multimodal.extractor import MultimodalExtractor


def parse_image_bytes(content: bytes, source: str) -> list[Chunk]:
    extractor = MultimodalExtractor()
    return extractor.extract(content, source)

