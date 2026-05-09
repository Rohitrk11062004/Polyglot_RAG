from __future__ import annotations

import re

from src.core.contracts import Chunk
from src.features.ingestion.chunking import chunk_text


def parse_pdf_bytes(content: bytes, source: str) -> list[Chunk]:
    text = extract_pdf_text(content)
    return [Chunk(text=c, source=source, source_mode="doc") for c in chunk_text(text)]


def parse_pdf_text(text: str, source: str) -> list[Chunk]:
    return [Chunk(text=c, source=source, source_mode="doc") for c in chunk_text(text)]


def extract_pdf_text(content: bytes) -> str:
    try:
        import fitz  # type: ignore

        document = fitz.open(stream=content, filetype="pdf")
        pages: list[str] = []
        for idx in range(len(document)):
            page = document.load_page(idx)
            pages.append(page.get_text("text") or "")
        document.close()
        return _sanitize_pdf_text("\n".join(pages))
    except Exception:
        return ""


def _sanitize_pdf_text(text: str) -> str:
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        # Drop common PDF object/xref noise patterns that poison retrieval.
        if re.match(r"^\d{6,}\s+\d{5}\s+n$", s):
            continue
        if re.match(r"^(obj|endobj|xref|trailer|startxref|%%EOF)$", s, flags=re.IGNORECASE):
            continue
        if "00000 n" in s and len(s.split()) > 4:
            continue
        lines.append(s)
    return "\n".join(lines)

