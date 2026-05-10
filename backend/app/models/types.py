"""Custom column types.

`Vector384` is a small adapter so models work on both Postgres (with pgvector) and
SQLite (used in unit tests, no extension required). On Postgres it compiles to
`vector(384)`; on SQLite it stores JSON. Cosine similarity is delegated either to
pgvector's `<=>` operator or to a Python helper (see app.ingestion.embedder).
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import JSON, types
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from ..config import get_settings

EMBEDDING_DIM = get_settings().embedding_dim


def UuidPK() -> Any:
    """UUID primary key column generator. PG native on postgres, CHAR(36) elsewhere."""
    return types.TypeDecorator


class _VectorJSON(types.TypeDecorator):
    """JSON-backed list-of-floats fallback used when not on Postgres."""

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value, dialect):  # type: ignore[override]
        if value is None:
            return None
        return list(value)

    def process_result_value(self, value, dialect):  # type: ignore[override]
        if value is None:
            return None
        if isinstance(value, str):
            return json.loads(value)
        return list(value)


def Vector384():  # noqa: N802 - mimics SQLAlchemy column-type style
    """Return a column type for a 384-dim float vector that works on PG and SQLite."""
    try:
        from pgvector.sqlalchemy import Vector  # type: ignore

        pg_type = Vector(EMBEDDING_DIM)
    except Exception:  # pragma: no cover
        pg_type = None

    class _DialectAware(types.TypeDecorator):
        impl = JSON
        cache_ok = True

        def load_dialect_impl(self, dialect):
            if dialect.name == "postgresql" and pg_type is not None:
                return dialect.type_descriptor(pg_type)
            return dialect.type_descriptor(_VectorJSON())

        def process_bind_param(self, value, dialect):
            if value is None:
                return None
            if dialect.name == "postgresql" and pg_type is not None:
                return list(value)
            return list(value)

        def process_result_value(self, value, dialect):
            if value is None:
                return None
            if isinstance(value, str):
                return json.loads(value)
            return list(value)

    return _DialectAware()


class GUID(types.TypeDecorator):
    """Cross-dialect UUID type. Native uuid on PG; CHAR(36) elsewhere."""

    impl = types.CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(types.CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, uuid.UUID):
            return value if dialect.name == "postgresql" else str(value)
        return uuid.UUID(str(value)) if dialect.name == "postgresql" else str(uuid.UUID(str(value)))

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))
