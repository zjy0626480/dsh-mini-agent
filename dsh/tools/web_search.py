"""web_search: query a search engine result page and extract links.

DuckDuckGo is the primary source. If it is blocked or throttled, the tool
falls back to Bing so the agent still works behind restrictive networks.
"""

from __future__ import annotations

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
    "Search the web for a short query and return the top result titles, URLs "
    "and snippets. Use it for fresh facts, news or unfamiliar terms."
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


def _format(items: list[dict[str, str]], engine: str) -> ToolResult:
    lines = []
    for index, item in enumerate(items, 1):
        lines.append(
            f"{index}. {item['title']}\n   URL: {item['url']}\n   摘要: {item['snippet']}"
        )
    return ToolResult(True, "\n".join(lines), {"results": items, "engine": engine})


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
    return _format(items, "duckduckgo") if items else ToolResult(False, "DuckDuckGo 无结果")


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
    return _format(items, "bing") if items else ToolResult(False, "Bing 无结果")


def search(query: str, limit: int = 5, timeout: float = 15.0) -> ToolResult:
    query = (query or "").strip()
    if not query:
        return ToolResult(False, "搜索关键词为空，请提供 query。")

    limit = max(1, min(int(limit or 5), 10))
    primary = _search_duckduckgo(query, limit, timeout)
    if primary.ok:
        return primary

    fallback = _search_bing(query, limit, timeout)
    if fallback.ok:
        return fallback

    return ToolResult(
        False,
        "两个搜索源都没有返回可解析结果（可能被限流或关键词无匹配）。"
        "请换一个关键词，或稍后重试。"
        f" DuckDuckGo: {primary.content[:120]} | Bing: {fallback.content[:120]}",
    )
