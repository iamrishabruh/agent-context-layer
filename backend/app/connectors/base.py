"""Connector ABC and shared types."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


@dataclass
class SourceMetadata:
    kind: str
    name: str
    tags: list[str] = field(default_factory=list)
    required_role: str = "engineer"


@dataclass
class NormalizedItem:
    """Common shape produced by every connector. Either `body` is enough on its own,
    or `title` + `body` together form the indexed document."""

    external_id: str
    kind: str  # "document" or "message"
    title: str
    body: str
    author_email: str | None = None
    channel: str | None = None
    project: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    extra: dict[str, Any] = field(default_factory=dict)


class Connector(ABC):
    """Common interface every connector implements."""

    kind: str = ""
    item_kind: str = "document"  # override in subclasses where appropriate

    def __init__(self, fixtures_root: Path):
        self.root = Path(fixtures_root) / self.kind

    @abstractmethod
    def fetch_items(self) -> list[dict[str, Any]]:
        """Return raw items as loaded from the source (or fixture)."""

    @abstractmethod
    def normalize_item(self, raw: dict[str, Any]) -> NormalizedItem:
        """Translate a raw item into a NormalizedItem."""

    def get_source_metadata(self) -> SourceMetadata:
        meta_path = self.root / "source.json"
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        return SourceMetadata(
            kind=data["kind"],
            name=data["name"],
            tags=data.get("tags", []),
            required_role=data.get("required_role", "engineer"),
        )

    def _load_items(self) -> list[dict[str, Any]]:
        items_path = self.root / "items.json"
        if not items_path.exists():
            return []
        return json.loads(items_path.read_text(encoding="utf-8"))

    @staticmethod
    def _resolve_timestamp(raw: dict[str, Any]) -> datetime:
        now = datetime.now(timezone.utc)
        if "posted_days_ago" in raw:
            return now - timedelta(days=int(raw["posted_days_ago"]))
        if "updated_days_ago" in raw:
            return now - timedelta(days=int(raw["updated_days_ago"]))
        return now


_REGISTRY: dict[str, type[Connector]] = {}


def register(cls: type[Connector]) -> type[Connector]:
    _REGISTRY[cls.kind] = cls
    return cls


def get_connector(kind: str, fixtures_root: Path) -> Connector:
    if kind not in _REGISTRY:
        raise KeyError(f"Unknown connector kind: {kind}")
    return _REGISTRY[kind](fixtures_root)


def all_connectors(fixtures_root: Path) -> list[Connector]:
    return [_REGISTRY[k](fixtures_root) for k in sorted(_REGISTRY.keys())]
