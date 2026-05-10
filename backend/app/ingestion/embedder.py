"""Deterministic embedder.

The default embedder is intentionally not a learned model: it uses a hashed
unigram + bigram bag-of-tokens projection into a fixed-dim vector, then L2
normalizes. This is good enough to differentiate the seeded fixtures and is
*reproducible*, which is critical for the eval suite.

The interface mirrors what a real embedding provider would return so the call
site can be swapped without touching the pipeline.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterable

from ..config import get_settings

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "")]


def _ngrams(tokens: list[str], n: int) -> Iterable[str]:
    if n == 1:
        yield from tokens
        return
    for i in range(len(tokens) - n + 1):
        yield " ".join(tokens[i : i + n])


def _hash_to_index(token: str, dim: int) -> tuple[int, int]:
    """Return (index, sign) using two different hash channels."""
    h1 = int(hashlib.sha1(token.encode("utf-8")).hexdigest(), 16)
    h2 = int(hashlib.md5(token.encode("utf-8")).hexdigest(), 16)
    return h1 % dim, 1 if (h2 % 2 == 0) else -1


def embed_text(text: str, dim: int | None = None) -> list[float]:
    settings = get_settings()
    d = dim or settings.embedding_dim
    vec = [0.0] * d
    toks = _tokens(text)
    if not toks:
        return vec
    for token in _ngrams(toks, 1):
        idx, sign = _hash_to_index(token, d)
        vec[idx] += float(sign)
    for token in _ngrams(toks, 2):
        idx, sign = _hash_to_index("BG_" + token, d)
        vec[idx] += 0.5 * float(sign)
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def cosine_similarity(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b:
        return 0.0
    n = min(len(a), len(b))
    dot = 0.0
    na = 0.0
    nb = 0.0
    for i in range(n):
        dot += a[i] * b[i]
        na += a[i] * a[i]
        nb += b[i] * b[i]
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (math.sqrt(na) * math.sqrt(nb))
