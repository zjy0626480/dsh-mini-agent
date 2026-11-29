"""web_search: merge results from multiple search backends.

Supported backends: DuckDuckGo HTML and Bing. Results from every backend are
merged, de-duplicated by URL and tagged with their source. Backends can be
configured with DSH_SEARCH_BACKENDS, e.g. "bing,duckduckgo".
"""

from __future__ import annotations

import os
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup

from .base import ToolResult

SEARCH_URL = "https://html.duckduckgo.com/html/"
BING_URL = "https://www.bing.com/search"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 dsh-mini-agent/0.1"
)

TOOL_DESCRIPTION = (
    "Search the web with multiple backends (DuckDuckGo and Bing) and return "
    "deduplicated titles, URLs and snippets. Use it for fresh facts, news or "
    "unfamiliar terms."
)

TOOL_PARAMETERS = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "description": "The search query."},
        "limit": {
            "type": "integer",
            "description": "Maximum number of results (1-10).",
            "minimum": 1,
            "maximum": 10,
        },
    },
    "required": ["query"],
}


def _unwrap_ddg_link(href: str) -> str:
    """DuckDuckGo wraps targets in /l/?uddg=...; recover the real address."""
    parsed = urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path == "/l/":
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return target or href
    if href.startswith("//"):
        return "https:" + href
    return href


def _format(items: list[dict[str, str]], engines: str) -> ToolResult:
    lines = []
    for index, item in enumerate(items, 1):
        source = item.get("source", "")
        suffix = f"  [{source}]" if source else ""
        lines.append(
            f"{index}. {item['title']}{suffix}\n   URL: {item['url']}\n   摘要: {item['snippet']}"
        )
    return ToolResult(True, "\n".join(lines), {"results": items, "engine": engines})


def _search_duckduckgo(query: str, limit: int, timeout: float) -> ToolResult:
    try:
        response = requests.get(
            SEARCH_URL,
            params={"q": query, "kl": "cn-zh"},
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        return ToolResult(False, f"DuckDuckGo 请求失败：{exc}")

    soup = BeautifulSoup(response.text, "html.parser")
    items: list[dict[str, str]] = []
    for node in soup.select("div.result")[:limit]:
        anchor = node.select_one("a.result__a")
        if anchor is None:
            continue
        snippet_node = node.select_one("a.result__snippet") or node.select_one(
            ".result__snippet"
        )
        items.append(
            {
                "title": anchor.get_text(" ", strip=True),
                "url": _unwrap_ddg_link(anchor.get("href", "")),
                "snippet": snippet_node.get_text(" ", strip=True)
                if snippet_node
                else "",
            }
        )
    return (
        ToolResult(True, "", {"results": items})
        if items
        else ToolResult(False, "DuckDuckGo 无结果")
    )


def _search_bing(query: str, limit: int, timeout: float) -> ToolResult:
    try:
        response = requests.get(
            BING_URL,
            params={"q": query, "setlang": "zh-hans"},
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        return ToolResult(False, f"Bing 请求失败：{exc}")

    soup = BeautifulSoup(response.text, "html.parser")
    items: list[dict[str, str]] = []
    for node in soup.select("li.b_algo")[:limit]:
        anchor = node.select_one("h2 a")
        if anchor is None:
            continue
        snippet_node = node.select_one(".b_caption p") or node.select_one("p")
        items.append(
            {
                "title": anchor.get_text(" ", strip=True),
                "url": anchor.get("href", ""),
                "snippet": snippet_node.get_text(" ", strip=True)
                if snippet_node
                else "",
            }
        )
    return (
        ToolResult(True, "", {"results": items})
        if items
        else ToolResult(False, "Bing 无结果")
    )


BACKENDS = {
    "duckduckgo": _search_duckduckgo,
    "bing": _search_bing,
}


def _normalise_backends(value) -> list[str]:
    if isinstance(value, str):
        names = [part.strip().lower() for part in value.split(",") if part.strip()]
    elif isinstance(value, (list, tuple)):
        names = [str(part).strip().lower() for part in value]
    else:
        names = []
    valid = [name for name in names if name in BACKENDS]
    return valid or ["duckduckgo", "bing"]


def search(
    query: str,
    limit: int = 5,
    timeout: float = 15.0,
    backends: str | list[str] | None = None,
) -> ToolResult:
    query = (query or "").strip()
    if not query:
        return ToolResult(False, "搜索关键词为空，请提供 query。")

    limit = max(1, min(int(limit or 5), 10))
    chosen = _normalise_backends(
        backends or os.environ.get("DSH_SEARCH_BACKENDS", "duckduckgo,bing")
    )

    collected: list[dict[str, str]] = []
    seen: set[str] = set()
    used: list[str] = []
    errors: list[str] = []

    for name in chosen:
        backend_result = BACKENDS[name](query, limit, timeout)
        if not backend_result.ok:
            errors.append(f"{name}: {backend_result.content[:120]}")
            continue
        used.append(name)
        for item in backend_result.data.get("results", []):
            key = (item.get("url") or item.get("title") or "").rstrip("/").lower()
            if not key or key in seen:
                continue
            seen.add(key)
            tagged = dict(item)
            tagged["source"] = name
            collected.append(tagged)
            if len(collected) >= limit:
                break
        if len(collected) >= limit:
            break

    if not collected:
        return ToolResult(
            False,
            "所有搜索后端都没有返回可用结果。"
            + (" | ".join(errors) if errors else "请换一个关键词后重试。"),
        )

    return _format(collected[:limit], "+".join(used))
