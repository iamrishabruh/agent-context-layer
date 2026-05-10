from __future__ import annotations

from typing import Any

from .base import Connector, NormalizedItem, register


@register
class SlackConnector(Connector):
    kind = "slack"
    item_kind = "message"

    def fetch_items(self) -> list[dict[str, Any]]:
        return self._load_items()

    def normalize_item(self, raw: dict[str, Any]) -> NormalizedItem:
        return NormalizedItem(
            external_id=raw["external_id"],
            kind="message",
            title=raw.get("channel", "#unknown"),
            body=raw["body"],
            author_email=raw.get("author_email"),
            channel=raw.get("channel"),
            project=raw.get("project"),
            timestamp=self._resolve_timestamp(raw),
            extra=raw.get("extra", {}),
        )
