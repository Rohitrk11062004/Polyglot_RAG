from pathlib import Path

from src.core.contracts import Chunk
from src.features.ingestion.audio_video_loader import transcribe_audio_video_text
from src.features.ingestion.image_loader import parse_image_bytes
from src.features.ingestion.pdf_parser import parse_pdf_bytes, parse_pdf_text
from src.features.ingestion.structured_loader import parse_structured_bytes, parse_structured_text


class DocumentLoader:
    STRUCTURED_EXTS = {".docx", ".xlsx", ".csv", ".pptx", ".html", ".json", ".txt", ".md"}
    IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
    AV_EXTS = {".mp3", ".wav", ".mp4", ".m4a", ".webm"}

    def load(self, source: str, text: str) -> list[Chunk]:
        ext = Path(source).suffix.lower()
        if ext == ".pdf":
            return parse_pdf_text(text, source)
        if ext in self.STRUCTURED_EXTS:
            return parse_structured_text(text, source)
        if ext in self.IMAGE_EXTS:
            return parse_image_bytes(text.encode("utf-8"), source)
        if ext in self.AV_EXTS:
            return transcribe_audio_video_text(text, source)
        return parse_structured_text(text, source)

    def load_bytes(self, source: str, content: bytes) -> list[Chunk]:
        ext = Path(source).suffix.lower()
        if ext == ".pdf":
            return parse_pdf_bytes(content, source)
        if ext in self.IMAGE_EXTS:
            return parse_image_bytes(content, source)
        if ext in self.AV_EXTS:
            text = content.decode("utf-8", errors="ignore")
            return transcribe_audio_video_text(text, source)
        return parse_structured_bytes(content, source, ext)


