"""Tool registry and the default set of built-in tools."""

from __future__ import annotations

from ..config import Settings
from .base import ToolResult, ToolSpec
from .get_time import TOOL_DESCRIPTION as TIME_DESC
from .get_time import TOOL_PARAMETERS as TIME_PARAMS
from .get_time import get_time
from .web_fetch import TOOL_DESCRIPTION as FETCH_DESC
from .web_fetch import TOOL_PARAMETERS as FETCH_PARAMS
from .web_fetch import fetch
from .web_search import TOOL_DESCRIPTION as SEARCH_DESC
from .web_search import TOOL_PARAMETERS as SEARCH_PARAMS
from .web_search import search


class ToolRegistry:
    """Holds tool specifications and exposes OpenAI-compatible schemas."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def names(self) -> list[str]:
        return sorted(self._tools)

    def specs(self) -> list[ToolSpec]:
        return [self._tools[name] for name in self.names()]

    def schemas(self) -> list[dict]:
        return [spec.schema() for spec in self.specs()]

    def call(self, name: str, args: dict) -> ToolResult:
        spec = self._tools.get(name)
        if spec is None:
            return ToolResult(False, f"未知工具：{name}。可用工具：{', '.join(self.names())}")
        try:
            return spec.handler(**(args or {}))
        except TypeError as exc:
            return ToolResult(False, f"工具 {name} 的参数不匹配：{exc}")
        except Exception as exc:  # keep the agent loop alive on tool failure
            return ToolResult(False, f"工具 {name} 执行异常：{type(exc).__name__}: {exc}")


def build_default_registry(settings: Settings) -> ToolRegistry:
    registry = ToolRegistry()

    def run_search(query: str, limit: int | None = None) -> ToolResult:
        return search(
            query,
            limit=limit or settings.search_limit,
            backends=settings.search_backends,
        )

    def run_fetch(url: str, max_chars: int | None = None) -> ToolResult:
        return fetch(url, max_chars=max_chars or settings.fetch_chars)

    registry.register(
        ToolSpec("get_time", TIME_DESC, TIME_PARAMS, get_time)
    )
    registry.register(
        ToolSpec("web_search", SEARCH_DESC, SEARCH_PARAMS, run_search)
    )
    registry.register(
        ToolSpec("web_fetch", FETCH_DESC, FETCH_PARAMS, run_fetch)
    )
    return registry


__all__ = ["ToolRegistry", "build_default_registry", "ToolResult", "ToolSpec"]
