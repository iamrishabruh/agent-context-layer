"""Ingestion: chunking, embedding, and pipeline that turns connector items into rows."""

from .chunker import chunk_text
from .embedder import cosine_similarity, embed_text
from .pipeline import ingest_all_sources

__all__ = ["chunk_text", "cosine_similarity", "embed_text", "ingest_all_sources"]
