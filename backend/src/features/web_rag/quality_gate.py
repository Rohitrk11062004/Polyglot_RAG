from __future__ import annotations

import re

from src.core.settings import settings

BOILERPLATE_PATTERNS = [
    r"cookie",
    r"subscribe",
    r"javascript is required",
    r"accept all",
]


def evaluate_page(raw_html: str, extracted_text: str) -> tuple[bool, float, str]:
    raw_len = max(len(raw_html), 1)
    ext = extracted_text.strip()
    ext_len = len(ext)
    # Raw HTML is often huge (scripts, JSON-LD); ratio vs full document rejects good extractions.
    content_ratio = ext_len / raw_len
    min_chars = int(settings.web_rag_min_extracted_chars)
    density_ok = content_ratio >= settings.web_rag_min_content_ratio or ext_len >= min_chars
    if not density_ok:
        return False, content_ratio, "low_dom_density"
    tokens = extracted_text.lower().split()
    if not tokens:
        return False, 0.0, "empty_content"
    bp_hits = 0
    for tok in tokens:
        if any(re.search(p, tok) for p in BOILERPLATE_PATTERNS):
            bp_hits += 1
    bp_ratio = bp_hits / len(tokens)
    if bp_ratio > 0.30:
        return False, 1 - bp_ratio, "boilerplate_heavy"
    return True, max(content_ratio, 1 - bp_ratio), "ok"

