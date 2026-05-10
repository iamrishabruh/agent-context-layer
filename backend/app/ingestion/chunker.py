"""Chunker: simple paragraph-aware splitter with a soft size cap.

The MVP indexes whole documents because the fixture corpus is small. Chunking
exists as a real function so the pipeline can be flipped to chunk-level vectors
without a structural change.
"""

from __future__ import annotations


def chunk_text(text: str, max_chars: int = 1200, overlap: int = 80) -> list[str]:
    if not text:
        return []
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    buf = ""
    for p in paragraphs:
        if len(buf) + len(p) + 2 <= max_chars:
            buf = (buf + "\n\n" + p) if buf else p
        else:
            if buf:
                chunks.append(buf)
            if len(p) > max_chars:
                start = 0
                while start < len(p):
                    end = min(start + max_chars, len(p))
                    chunks.append(p[start:end])
                    if end == len(p):
                        break
                    start = end - overlap
                buf = ""
            else:
                buf = p
    if buf:
        chunks.append(buf)
    return chunks
