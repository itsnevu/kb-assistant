"""Chunking berbasis karakter (700/140) yang menghormati batas paragraf/kalimat."""
from __future__ import annotations

import re

from core import config

TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def count_tokens(text: str) -> int:
    return len(TOKEN_RE.findall(text))


def _boundary(text: str, start: int, end: int) -> int:
    """Cari titik potong terbaik (paragraf > kalimat > spasi) di 40% akhir jendela."""
    if end >= len(text):
        return len(text)
    window_start = start + int((end - start) * 0.6)
    for pat in ("\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " "):
        pos = text.rfind(pat, window_start, end)
        if pos != -1:
            return pos + len(pat)
    return end


def chunk_text(text: str, size: int = config.CHUNK_SIZE, overlap: int = config.CHUNK_OVERLAP) -> list[dict]:
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("size harus > 0 dan 0 <= overlap < size")
    text = (text or "").strip()
    if not text:
        return []
    chunks, start, idx = [], 0, 0
    while start < len(text):
        end = _boundary(text, start, min(start + size, len(text)))
        piece = text[start:end].strip()
        if piece:
            chunks.append({"index": idx, "text": piece, "tokens": count_tokens(piece), "start": start, "end": end})
            idx += 1
        if end >= len(text):
            break
        nxt = max(end - overlap, start + 1)
        # mulai di awal kata agar potongan tidak terbelah
        sp = text.find(" ", nxt, end)
        start = sp + 1 if sp != -1 and sp + 1 < end else nxt
    return chunks
