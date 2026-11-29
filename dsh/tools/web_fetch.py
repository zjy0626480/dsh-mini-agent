"""web_fetch: download a web page and reduce it to readable plain text."""

from __future__ import annotations

import re
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from .base import ToolResult

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 dsh-mini-agent/0.1"
)
MAX_DOWNLOAD_BYTES = 3_000_000
DROP_TAGS = ("script", "style", "noscript", "svg", "nav", "footer", "form")

TOOL_DESCRIPTION = (
    "Fetch a URL and return its title and readable text. Use it after web_search "
    "when a snippet is not enough. HTML pages are converted to plain text."
)

TOOL_PARAMETERS = {
    "type": "object",
    "properties": {
        "url": {"type": "string", "description": "Absolute http:// or https:// URL."},
        "max_chars": {
            "type": "integer",
            "description": "Maximum characters of text to return (default 6000).",
            "minimum": 500,
            "maximum": 20000,
        },
    },
    "required": ["url"],
}


def fetch(url: str, max_chars: int = 6000, timeout: float = 15.0) -> ToolResult:
    url = (url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ToolResult(False, "URL 无效：只接受以 http:// 或 https:// 开头的绝对地址。")

    max_chars = max(500, min(int(max_chars or 6000), 20000))
    try:
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"},
            timeout=timeout,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        return ToolResult(False, f"抓取失败：{exc}")

    if len(response.content) > MAX_DOWNLOAD_BYTES:
        return ToolResult(
            False,
            f"页面超过 {MAX_DOWNLOAD_BYTES // 1_000_000} MB，已跳过以免占用过多内存。",
        )

    if not response.encoding:
        response.encoding = response.apparent_encoding or "utf-8"
    soup = BeautifulSoup(response.text, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for tag in soup(list(DROP_TAGS)):
        tag.decompose()

    body = soup.find("article") or soup.find("main") or soup.body or soup
    text = body.get_text("\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    truncated = len(text) > max_chars
    visible = text[:max_chars]

    header = f"标题：{title or '(无)'}\n最终 URL：{response.url}\n"
    tail = "\n\n[正文已截断]" if truncated else ""
    return ToolResult(
        True,
        header + "\n" + visible + tail,
        {"title": title, "url": response.url, "truncated": truncated},
    )
