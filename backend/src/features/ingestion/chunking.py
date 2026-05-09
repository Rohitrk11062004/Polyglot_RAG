def chunk_text(text: str, size: int = 400, overlap: int = 40) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    i = 0
    while i < len(words):
        j = min(i + size, len(words))
        chunks.append(" ".join(words[i:j]))
        if j >= len(words):
            break
        i = max(j - overlap, i + 1)
    return chunks

