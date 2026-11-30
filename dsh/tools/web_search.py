"""web_search: parallel multi-backend search with RRF fusion.

Backends: DuckDuckGo HTML, Bing (cn index) and optional Bing global. All
configured backends are queried concurrently; results are de-duplicated by
normalised URL, fused with Reciprocal Rank Fusion and tagged with every source
that returned them. A single failing backend never aborts the whole search.

Configure backends with DSH_SEARCH_BACKENDS, e.g. "duckduckgo,bing".
"""

from __future__ import annotations

import base64
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup

from .base import ToolResult

DUCKDUCKGO_URL = "https://html.duckduckgo.com/html/"
BING_URL = "https://cn.bing.com/search"
BING_GLOBAL_URL = "https://www.bing.com/search"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 dsh-mini-agent/0.1"
)
RRF_K = 60
DEFAULT_BACKENDS = "duckduckgo,bing"

TOOL_DESCRIPTION = (
    "Search the web with multiple backends (DuckDuckGo and Bing) in parallel and "
    "return RRF-fused, deduplicated titles, URLs and snippets. Use it for fresh "
    "facts, news or unfamiliar terms; call get_time first for time-sensitive "
    "questions, then web_fetch when a snippet needs verification."
)

TOOL_PARAMETERS = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "description": "The search query."},
        "limit": {
            "type": "integer",
            "description": "Maximum number of merged results (1-10).",
            "minimum": 1,
            "maximum": 10,
        },
    },
    "required": ["query"],
}

TRACKING_PARAMS = {"fbclid", "gclid", "msclkid", "ref", "ref_src", "spm", "from"}
BACKEND_WEIGHTS = {"duckduckgo": 1.0, "bing": 1.0, "bing-global": 1.0}


def _normalise_url(url: str) -> str:
    """Stable de-duplication key: drop fragments, tracking params and trailing /."""
    try:
        parsed = urlsplit(url)
    except ValueError:
        return url.strip().lower()
    if not parsed.scheme or not parsed.netloc:
        return url.strip().lower()
    query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in TRACKING_PARAMS
    ]
    path = parsed.path.rstrip("/") or "/"
    return urlunsplit(
        (parsed.scheme.lower(), parsed.netloc.lower(), path, urlencode(query), "")
    )


def _unwrap_ddg(href: str) -> str:
    parsed = urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path == "/l/":
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return target or href
    if href.startswith("//"):
        return "https:" + href
    return href


def _unwrap_bing(href: str) -> str:
    """/ck/a?u=a1<base64url> wraps the real target on some Bing links."""
    parsed = urlparse(href)
    if parsed.netloc.endswith("bing.com") and parsed.path.startswith("/ck/a"):
        encoded = parse_qs(parsed.query).get("u", [""])[0]
        if encoded.startswith("a1"):
            body = encoded[2:]
            padding = "=" * (-len(body) % 4)
            try:
                return base64.urlsafe_b64decode(body + padding).decode("utf-8", "ignore")
            except Exception:
                return href
    return href


def _search_duckduckgo(query: str, limit: int, timeout: float) -> list[dict]:
    response = requests.get(
        DUCKDUCKGO_URL,
        params={"q": query, "kl": "cn-zh"},
        headers={"User-Agent": USER_AGENT},
        timeout=(6, timeout),
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    items: list[dict] = []
    for node in soup.select("div.result"):
        anchor = node.select_one("a.result__a")
        if anchor is None or not anchor.get("href"):
            continue
        title = anchor.get_text(" ", strip=True)
        url = _unwrap_ddg(anchor["href"])
        if not title or not url.startswith("http"):
            continue
        snippet_node = node.select_one("a.result__snippet") or node.select_one(
            ".result__snippet"
        )
        items.append(
            {
                "title": title,
                "url": url,
                "snippet": snippet_node.get_text(" ", strip=True)[:300]
                if snippet_node
                else "",
            }
        )
        if len(items) >= limit:
            break
    return items


def _parse_bing(text: str, limit: int) -> list[dict]:
    soup = BeautifulSoup(text, "html.parser")
    items: list[dict] = []
    for node in soup.select("li.b_algo"):
        anchor = node.select_one("h2 a[href]") or node.select_one("h3 a[href]")
        if anchor is None:
            continue
        title = anchor.get_text(" ", strip=True)
        url = _unwrap_bing(anchor.get("href", ""))
        if not title or not url.startswith("http"):
            continue
        snippet_node = node.select_one(".b_caption p") or node.select_one("p")
        items.append(
            {
                "title": title,
                "url": url,
                "snippet": snippet_node.get_text(" ", strip=True)[:300]
                if snippet_node
                else "",
            }
        )
        if len(items) >= limit:
            break
    return items


def _search_bing(query: str, limit: int, timeout: float) -> list[dict]:
    response = requests.get(
        BING_URL,
        params={"q": query, "setlang": "zh-hans"},
        headers={"User-Agent": USER_AGENT},
        timeout=(6, timeout),
    )
    response.raise_for_status()
    return _parse_bing(response.text, limit)


def _search_bing_global(query: str, limit: int, timeout: float) -> list[dict]:
    response = requests.get(
        BING_GLOBAL_URL,
        params={"q": query, "setlang": "en"},
        headers={"User-Agent": USER_AGENT},
        timeout=(6, timeout),
    )
    response.raise_for_status()
    return _parse_bing(response.text, limit)


BACKENDS = {
    "duckduckgo": _search_duckduckgo,
    "bing": _search_bing,
    "bing-global": _search_bing_global,
}

BACKEND_FAMILY = {"duckduckgo": "duckduckgo", "bing": "bing", "bing-global": "bing"}
FAMILY_WEIGHTS = {"duckduckgo": 1.0, "bing": 1.0}


def _normalise_backends(value) -> list[str]:
    if isinstance(value, str):
        names = [part.strip().lower() for part in value.split(",") if part.strip()]
    elif isinstance(value, (list, tuple)):
        names = [str(part).strip().lower() for part in value]
    else:
        names = []
    valid = [name for name in names if name in BACKENDS]
    return list(dict.fromkeys(valid)) or _normalise_backends(DEFAULT_BACKENDS)


def _fuse(ranked: dict[str, list[dict]], chosen: list[str], limit: int) -> list[dict]:
    """RRF + round-robin: one index family counts once, every backend gets a slot."""
    entries: dict[str, dict] = {}
    for name in chosen:
        family = BACKEND_FAMILY.get(name, name)
        for rank, item in enumerate(ranked.get(name, []), 1):
            url = (item.get("url") or "").strip()
            key = _normalise_url(url) if url else item.get("title", "").lower()
            if not key:
                continue
            entry = entries.get(key)
            if entry is None:
                entry = {
                    "title": item.get("title", ""),
                    "url": url,
                    "snippet": item.get("snippet", ""),
                    "sources": [],
                    "family_rank": {},
                    "score": 0.0,
                }
                entries[key] = entry
            if name not in entry["sources"]:
                entry["sources"].append(name)
            previous = entry["family_rank"].get(family)
            if previous is None or rank < previous:
                entry["family_rank"][family] = rank
            if len(item.get("snippet", "")) > len(entry["snippet"]):
                entry["snippet"] = item["snippet"]

    for entry in entries.values():
        entry["score"] = round(
            sum(
                FAMILY_WEIGHTS.get(family, 1.0) / (RRF_K + rank)
                for family, rank in entry["family_rank"].items()
            ),
            5,
        )

    picked: list[dict] = []
    seen: set[str] = set()
    ordered_backends = sorted(
        chosen,
        key=lambda name: -FAMILY_WEIGHTS.get(BACKEND_FAMILY.get(name, name), 1.0),
    )
    cursors = {name: 0 for name in ordered_backends}
    while len(picked) < limit:
        advanced = False
        for name in ordered_backends:
            items = ranked.get(name, [])
            while cursors[name] < len(items):
                item = items[cursors[name]]
                cursors[name] += 1
                key = (
                    _normalise_url(item.get("url", ""))
                    if item.get("url")
                    else item.get("title", "").lower()
                )
                if not key or key in seen:
                    continue
                seen.add(key)
                entry = entries[key]
                entry.pop("family_rank", None)
                picked.append(entry)
                advanced = True
                break
            if len(picked) >= limit:
                break
        if not advanced or len(picked) >= limit:
            break
    return picked


def _format(items: list[dict], engines: str, meta: dict) -> ToolResult:
    lines = []
    for index, item in enumerate(items, 1):
        sources = item.get("sources") or []
        suffix = f"  [{'/'.join(sources)}]" if sources else ""
        lines.append(
            f"{index}. {item['title']}{suffix}\n"
            f"   URL: {item['url']}\n"
            f"   摘要: {item['snippet']}"
        )
    data = {"results": items, "engine": engines, **meta}
    return ToolResult(True, "\n".join(lines), data)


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
        backends or os.environ.get("DSH_SEARCH_BACKENDS", DEFAULT_BACKENDS)
    )

    ranked: dict[str, list[dict]] = {}
    reports: dict[str, dict] = {}
    errors: list[str] = []
    started_all = time.perf_counter()

    with ThreadPoolExecutor(max_workers=len(chosen)) as pool:
        started = {name: time.perf_counter() for name in chosen}
        futures = {
            pool.submit(BACKENDS[name], query, limit, timeout): name for name in chosen
        }
        try:
            for future in as_completed(futures, timeout=timeout + 3):
                name = futures[future]
                elapsed = int((time.perf_counter() - started[name]) * 1000)
                try:
                    items = future.result(timeout=0)
                except Exception as exc:
                    message = f"{type(exc).__name__}: {exc}"
                    errors.append(f"{name}: {message}")
                    reports[name] = {
                        "ok": False,
                        "count": 0,
                        "ms": elapsed,
                        "error": message[:200],
                    }
                    continue
                ranked[name] = items
                reports[name] = {
                    "ok": bool(items),
                    "count": len(items),
                    "ms": elapsed,
                    "error": "" if items else "no results",
                }
                if not items:
                    errors.append(f"{name}: 无结果")
        except Exception:
            for future, name in futures.items():
                if name in reports:
                    continue
                elapsed = int((time.perf_counter() - started[name]) * 1000)
                reports[name] = {
                    "ok": False,
                    "count": 0,
                    "ms": elapsed,
                    "error": "整体等待超时",
                }
                errors.append(f"{name}: 整体等待超时")

    items = _fuse(ranked, chosen, limit)
    if not items:
        detail = "；".join(errors) if errors else "请换一个关键词后重试。"
        return ToolResult(False, f"所有搜索后端都没有返回可用结果：{detail}")

    used = [name for name in chosen if reports.get(name, {}).get("ok")]
    meta = {
        "backends": reports,
        "errors": errors,
        "elapsed_ms": int((time.perf_counter() - started_all) * 1000),
    }
    return _format(items, "+".join(used), meta)
