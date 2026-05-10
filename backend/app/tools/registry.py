from __future__ import annotations

from .base import Tool

_REGISTRY: dict[str, Tool] = {}


def register_tool(tool: Tool) -> None:
    if not tool.name:
        raise ValueError("Tool.name must be set")
    _REGISTRY[tool.name] = tool


def get_tool(name: str) -> Tool:
    if name not in _REGISTRY:
        raise KeyError(f"Unknown tool: {name}")
    return _REGISTRY[name]


def all_tools() -> dict[str, Tool]:
    return dict(_REGISTRY)
