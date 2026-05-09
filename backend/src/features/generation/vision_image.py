"""Vision LLM calls for image → text (RAG indexing). OpenAI-compatible chat + image_url."""

from __future__ import annotations

import base64
import mimetypes

import httpx

from src.core.logger import log_event
from src.core.settings import settings
from src.features.generation.http_retry import sleep_before_llm_retry

_INDEX_PROMPT = (
    "You are preparing this image for search (RAG). Extract everything useful:\n"
    "- Every readable heading, label, caption, and annotation.\n"
    "- For diagrams: name each box/node and describe arrows/flow (what connects to what).\n"
    "- If it is a transformer or ML architecture diagram, say encoder vs decoder, attention blocks, etc.\n"
    "Output plain text with short bullet sections. Do not invent text that is not visible."
)


def _data_url(content: bytes, filename: str) -> str:
    mime, _ = mimetypes.guess_type(filename)
    if not mime or not mime.startswith("image/"):
        mime = "image/png"
    b64 = base64.standard_b64encode(content).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _message_content(prompt: str, data_url: str) -> list[dict]:
    return [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": data_url}},
    ]


def describe_image_for_rag(content: bytes, filename: str) -> tuple[str, bool]:
    """
    Returns (text, vision_llm_used). On failure or missing keys, vision_llm_used is False
    and text explains the situation (never a fake 'OCR extracted' string).
    """
    if not content:
        return "", False
    max_b = int(settings.image_vision_max_bytes)
    if len(content) > max_b:
        log_event("multimodal_vision_skipped", filename=filename, reason="file_too_large", bytes=len(content))
        return (
            f"[Image skipped: file larger than vision limit ({max_b} bytes). "
            f"Resize or export a smaller PNG/JPEG. Source: {filename}]",
            False,
        )

    data = _data_url(content, filename)
    if settings.groq_api_key:
        text = _post_vision(
            url="https://api.groq.com/openai/v1/chat/completions",
            model=settings.groq_vision_model,
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            content=_message_content(_INDEX_PROMPT, data),
            provider_label="groq",
        )
        if text:
            log_event("multimodal_vision_ok", filename=filename, provider="groq", preview_chars=min(200, len(text)))
            return text.strip(), True
        log_event("multimodal_vision_failed", filename=filename, provider="groq")
    if settings.openrouter_api_key:
        text = _post_vision(
            url="https://openrouter.ai/api/v1/chat/completions",
            model=settings.openrouter_vision_model,
            headers={
                "Authorization": f"Bearer {settings.openrouter_api_key}",
                "Content-Type": "application/json",
            },
            content=_message_content(_INDEX_PROMPT, data),
            provider_label="openrouter",
        )
        if text:
            log_event("multimodal_vision_ok", filename=filename, provider="openrouter", preview_chars=min(200, len(text)))
            return text.strip(), True
        log_event("multimodal_vision_failed", filename=filename, provider="openrouter")

    log_event("multimodal_vision_skipped", filename=filename, reason="no_api_key_or_empty_response")
    return (
        "[Image was not converted to text: no working vision API key or the vision call failed. "
        "Set GROQ_API_KEY (with groq_vision_model) or OPENROUTER_API_KEY, and keep enable_image_vision_indexing=true. "
        f"File: {filename}]",
        False,
    )


def _post_vision(
    url: str,
    model: str,
    headers: dict[str, str],
    content: list[dict],
    provider_label: str,
) -> str:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "temperature": 0.1,
    }
    max_attempts = max(1, int(settings.llm_retry_attempts))
    hdrs = {**headers, "Content-Type": "application/json"}
    with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
        for attempt in range(1, max_attempts + 1):
            try:
                response = client.post(url, json=payload, headers=hdrs)
                response.raise_for_status()
                data = response.json()
                out = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                return str(out).strip()
            except httpx.HTTPStatusError as e:
                code = e.response.status_code if e.response is not None else 0
                if settings.enable_llm_logging:
                    log_event(
                        "vision_http_error",
                        provider=provider_label,
                        model=model,
                        status_code=code,
                        detail=e.response.text[:500] if e.response is not None else "",
                    )
                retryable = code in {429, 500, 502, 503, 504}
                if not retryable or attempt >= max_attempts:
                    return ""
                sleep_before_llm_retry(code, attempt)
            except httpx.RequestError:
                if attempt >= max_attempts:
                    return ""
                sleep_before_llm_retry(0, attempt)
    return ""
