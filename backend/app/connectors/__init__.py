"""Mock connectors. Each connector reads fixtures/<kind>/items.json + source.json
and exposes a uniform interface so a real connector can be swapped in without
changing the ingestion pipeline.
"""

from .base import Connector, NormalizedItem, SourceMetadata, all_connectors, get_connector
from .clickup import ClickUpConnector
from .drive import DriveConnector
from .gmail import GmailConnector
from .notion import NotionConnector
from .sharepoint import SharePointConnector
from .slack import SlackConnector

__all__ = [
    "ClickUpConnector",
    "Connector",
    "DriveConnector",
    "GmailConnector",
    "NormalizedItem",
    "NotionConnector",
    "SharePointConnector",
    "SlackConnector",
    "SourceMetadata",
    "all_connectors",
    "get_connector",
]
