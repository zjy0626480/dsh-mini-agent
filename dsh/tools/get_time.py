"""get_time: return the current date/time in a requested timezone.

The agent uses this before searching for time-sensitive facts (latest version,
release date, price, news) so that "now" is anchored instead of guessed.
"""

from __future__ import annotations

from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .base import ToolResult

TOOL_DESCRIPTION = (
    "Get the current date and time. Call this before searching for time-sensitive "
    "facts (latest release, news, prices, schedules) so the answer uses the real "
    "current date instead of the model's guessed date. Supports IANA timezones "
    "such as Asia/Shanghai or UTC."
)

TOOL_PARAMETERS = {
    "type": "object",
    "properties": {
        "timezone": {
            "type": "string",
            "description": "IANA timezone name, e.g. Asia/Shanghai. Defaults to the machine's local timezone.",
        },
        "format": {
            "type": "string",
            "description": "Optional strftime format, e.g. %Y-%m-%d %H:%M:%S.",
        },
    },
    "required": [],
}


def get_time(timezone: str | None = None, format: str | None = None) -> ToolResult:
    now_utc = datetime.now(dt_timezone.utc)

    try:
        if timezone:
            zone = ZoneInfo(timezone)
            now = now_utc.astimezone(zone)
            zone_label = timezone
        else:
            now = now_utc.astimezone()
            zone_label = str(now.tzinfo) or "local"
    except (ZoneInfoNotFoundError, ValueError) as exc:
        return ToolResult(
            False,
            f"无效时区：{timezone!r}。请使用 IANA 名称，例如 Asia/Shanghai 或 UTC。",
            {"error": str(exc)},
        )

    offset = now.strftime("%z")
    offset_label = f"UTC{offset[:3]}:{offset[3:]}" if offset else "UTC"
    iso = now.isoformat(timespec="seconds")

    if format:
        try:
            rendered = now.strftime(format)
        except ValueError as exc:
            return ToolResult(False, f"时间格式无效：{exc}")
    else:
        rendered = f"{now.strftime('%Y-%m-%d %H:%M:%S')} {offset_label}"

    weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.weekday()]
    content = (
        f"当前时间：{rendered}\n"
        f"时区：{zone_label}（{offset_label}）\n"
        f"星期：{weekday}\n"
        f"ISO 8601：{iso}\n"
        f"Unix 时间戳：{int(now.timestamp())}"
    )
    return ToolResult(
        True,
        content,
        {
            "iso": iso,
            "epoch": int(now.timestamp()),
            "timezone": zone_label,
            "utc_offset": offset_label,
            "weekday": weekday,
        },
    )
