"""Configuration loaded from environment variables and an optional .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_SYSTEM_PROMPT = (
    "你是一个运行在命令行里的轻量智能体。你可以调用 get_time、web_search 和 "
    "web_fetch 三个工具。遇到新闻、最新版本、发布日期、价格、赛事等时效性问题时，"
    "必须先调用 get_time 确认当前日期，再调用 web_search 检索；如果摘要不足以核实，"
    "继续调用 web_fetch 打开原始页面。回答要简洁明确，基于工具结果作答，并给出来源，"
    "不要编造链接或事实。"
)


def load_dotenv(path: str | Path = ".env") -> None:
    """Read KEY=VALUE lines into os.environ without overwriting real env vars."""
    file_path = Path(path)
    if not file_path.is_file():
        return
    for raw in file_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


@dataclass(frozen=True)
class Settings:
    api_key: str
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    timeout: float = 30.0
    max_rounds: int = 8
    search_limit: int = 5
    search_backends: str = "duckduckgo,bing"
    fetch_chars: int = 6000
    snapshot_dir: Path = Path("snapshots")


def settings_from_env(
    *,
    model: str | None = None,
    max_rounds: int | None = None,
    snapshot_dir: str | None = None,
) -> Settings:
    """Build settings, with explicit CLI options taking precedence."""
    load_dotenv()
    api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "缺少 DEEPSEEK_API_KEY。请复制 .env.example 为 .env 并填写密钥，"
            "或先执行 export DEEPSEEK_API_KEY=你的密钥。"
        )

    def _int(name: str, fallback: int) -> int:
        raw = os.environ.get(name, "").strip()
        try:
            return int(raw) if raw else fallback
        except ValueError:
            return fallback

    settings = Settings(
        api_key=api_key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL).strip(),
        model=os.environ.get("DEEPSEEK_MODEL", DEFAULT_MODEL).strip(),
        timeout=float(os.environ.get("DSH_TIMEOUT", "30") or 30),
        max_rounds=_int("DSH_MAX_ROUNDS", 8),
        search_limit=_int("DSH_SEARCH_LIMIT", 5),
        search_backends=os.environ.get("DSH_SEARCH_BACKENDS", "duckduckgo,bing").strip(),
        fetch_chars=_int("DSH_FETCH_CHARS", 6000),
        snapshot_dir=Path(os.environ.get("DSH_SNAPSHOT_DIR", "snapshots")),
    )
    overrides = {}
    if model:
        overrides["model"] = model
    if max_rounds is not None:
        overrides["max_rounds"] = max_rounds
    if snapshot_dir:
        overrides["snapshot_dir"] = Path(snapshot_dir)
    return replace(settings, **overrides) if overrides else settings
