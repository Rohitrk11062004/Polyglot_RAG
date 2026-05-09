from src.core.contracts import Chunk
from src.core.logger import log_event
from src.core.settings import settings
from src.features.generation.vision_image import describe_image_for_rag


class MultimodalExtractor:
    """Image → text for indexing. Uses a vision LLM when configured; never returns fake OCR strings."""

    _VLM_FILENAME_HINTS = (
        "chart",
        "table",
        "plot",
        "graph",
        "diagram",
        "architecture",
        "flowchart",
        "schematic",
        "transformer",
        "encoder",
        "decoder",
        "components",
        "figure",
        "infographic",
        "slide",
    )

    def extract(self, content: bytes, filename: str) -> list[Chunk]:
        mode = self._select_mode(filename)
        if settings.enable_image_vision_indexing:
            text, vision_used = describe_image_for_rag(content, filename)
            log_event(
                "multimodal_extract",
                filename=filename,
                extraction_mode=mode,
                vision_llm_used=vision_used,
                text_chars=len(text or ""),
            )
            meta = {"extraction_mode": mode, "vision_llm_used": vision_used}
            return [Chunk(text=text, source=filename, source_mode="doc", metadata=meta)]

        # Explicitly disabled: honest stub (legacy behavior misled users into thinking OCR ran).
        stub = (
            f"[Vision indexing disabled (enable_image_vision_indexing=false). "
            f"No text was read from image {filename} ({len(content)} bytes).]"
        )
        log_event("multimodal_extract_stub", filename=filename, extraction_mode=mode, reason="vision_disabled")
        return [
            Chunk(
                text=stub,
                source=filename,
                source_mode="doc",
                metadata={"extraction_mode": mode, "vision_llm_used": False},
            )
        ]

    @classmethod
    def _select_mode(cls, filename: str) -> str:
        lowered = filename.lower()
        if any(k in lowered for k in cls._VLM_FILENAME_HINTS):
            return "vlm"
        return "ocr"
