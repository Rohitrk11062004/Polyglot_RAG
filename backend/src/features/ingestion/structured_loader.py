from __future__ import annotations

import csv
import io
import json
from zipfile import BadZipFile

from src.core.contracts import Chunk
from src.features.ingestion.chunking import chunk_text


def parse_structured_text(text: str, source: str) -> list[Chunk]:
    return [Chunk(text=c, source=source, source_mode="doc") for c in chunk_text(text)]


def parse_structured_bytes(content: bytes, source: str, extension: str) -> list[Chunk]:
    ext = extension.lower()
    if ext == ".docx":
        text = _parse_docx_bytes(content)
        return parse_structured_text(text, source)
    if ext == ".pptx":
        text = _parse_pptx_bytes(content)
        return parse_structured_text(text, source)
    if ext == ".xlsx":
        text = _parse_xlsx_bytes(content)
        return parse_structured_text(text, source)
    if ext == ".csv":
        text = _parse_csv_bytes(content)
        return parse_structured_text(text, source)
    if ext == ".json":
        text = _parse_json_bytes(content)
        return parse_structured_text(text, source)
    if ext in {".txt", ".md", ".markdown", ".py", ".js", ".ts", ".html", ".htm", ".xml", ".yaml", ".yml"}:
        text = content.decode("utf-8", errors="ignore")
        return parse_structured_text(text, source)
    # Best-effort fallback to text decoding for non-binary file formats.
    text = content.decode("utf-8", errors="ignore")
    return parse_structured_text(text, source)


def _parse_csv_bytes(content: bytes) -> str:
    decoded = content.decode("utf-8", errors="ignore")
    reader = csv.reader(io.StringIO(decoded))
    rows = [" | ".join(row) for row in reader]
    return "\n".join(rows)


def _parse_json_bytes(content: bytes) -> str:
    try:
        payload = json.loads(content.decode("utf-8", errors="ignore"))
    except Exception:
        return content.decode("utf-8", errors="ignore")

    lines: list[str] = []

    def walk(node: object, prefix: str = "") -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                nxt = f"{prefix}.{key}" if prefix else str(key)
                walk(value, nxt)
            return
        if isinstance(node, list):
            for idx, value in enumerate(node):
                walk(value, f"{prefix}[{idx}]")
            return
        lines.append(f"{prefix}: {node}")

    walk(payload)
    return "\n".join(lines)


def _parse_docx_bytes(content: bytes) -> str:
    try:
        from docx import Document  # type: ignore

        doc = Document(io.BytesIO(content))
        lines = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        return "\n".join(lines)
    except (BadZipFile, ValueError, OSError):
        return content.decode("utf-8", errors="ignore")
    except Exception:
        return content.decode("utf-8", errors="ignore")


def _parse_pptx_bytes(content: bytes) -> str:
    try:
        from pptx import Presentation  # type: ignore

        presentation = Presentation(io.BytesIO(content))
        lines: list[str] = []
        for slide in presentation.slides:
            for shape in slide.shapes:
                text = getattr(shape, "text", "")
                if text and text.strip():
                    lines.append(text.strip())
        return "\n".join(lines)
    except (BadZipFile, ValueError, OSError):
        return content.decode("utf-8", errors="ignore")
    except Exception:
        return content.decode("utf-8", errors="ignore")


def _parse_xlsx_bytes(content: bytes) -> str:
    try:
        from openpyxl import load_workbook  # type: ignore

        wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        rows: list[str] = []
        for sheet in wb.worksheets:
            rows.append(f"[Sheet] {sheet.title}")
            for row in sheet.iter_rows(values_only=True):
                cells = [str(cell).strip() for cell in row if cell is not None and str(cell).strip()]
                if cells:
                    rows.append(" | ".join(cells))
        return "\n".join(rows)
    except (BadZipFile, ValueError, OSError):
        return content.decode("utf-8", errors="ignore")
    except Exception:
        return content.decode("utf-8", errors="ignore")

