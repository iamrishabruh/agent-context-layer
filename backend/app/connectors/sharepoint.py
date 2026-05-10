from __future__ import annotations

from typing import Any

from .base import Connector, NormalizedItem, register


@register
class SharePointConnector(Connector):
    kind = "sharepoint"
    item_kind = "document"

    def fetch_items(self) -> list[dict[str, Any]]:
        return self._load_items()

    def normalize_item(self, raw: dict[str, Any]) -> NormalizedItem:
        return NormalizedItem(
            external_id=raw["external_id"],
            kind="document",
            title=raw.get("title", raw["external_id"]),
            body=raw["body"],
            author_email=raw.get("author_email"),
            project=raw.get("project"),
            timestamp=self._resolve_timestamp(raw),
            extra=raw.get("extra", {}),
        )
