"""Session state: creation, forking, tool history and snapshots."""

from __future__ import annotations

import copy
import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ToolCallRecord:
    tool: str
    args: dict[str, Any]
    result: str
    ok: bool
    started_at: float
    duration_ms: int


@dataclass
class Session:
    id: str
    system_prompt: str
    messages: list[dict[str, Any]] = field(default_factory=list)
    tool_history: list[ToolCallRecord] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    parent_id: str | None = None


def create_session(system_prompt: str) -> Session:
    """Start a session with one deterministic system message."""
    return Session(
        id=uuid.uuid4().hex[:12],
        system_prompt=system_prompt,
        messages=[{"role": "system", "content": system_prompt}],
    )


def fork_session(origin: Session) -> Session:
    """Copy messages and tool records into an independent child session."""
    child = Session(
        id=uuid.uuid4().hex[:12],
        system_prompt=origin.system_prompt,
        messages=copy.deepcopy(origin.messages),
        tool_history=copy.deepcopy(origin.tool_history),
        parent_id=origin.id,
    )
    return child


def record_tool_call(
    session: Session,
    *,
    tool: str,
    args: dict[str, Any],
    result: str,
    ok: bool,
    started_at: float,
    duration_ms: int,
) -> ToolCallRecord:
    entry = ToolCallRecord(
        tool=tool,
        args=copy.deepcopy(args),
        result=result,
        ok=ok,
        started_at=started_at,
        duration_ms=duration_ms,
    )
    session.tool_history.append(entry)
    return entry


def snapshot_session(session: Session) -> dict[str, Any]:
    """Return a JSON-serializable deep copy of the current state."""
    return asdict(copy.deepcopy(session))


def restore_session(data: dict[str, Any]) -> Session:
    """Rebuild a session from a snapshot dictionary."""
    records = [ToolCallRecord(**item) for item in data.get("tool_history", [])]
    return Session(
        id=data.get("id") or uuid.uuid4().hex[:12],
        system_prompt=data.get("system_prompt", ""),
        messages=copy.deepcopy(data.get("messages", [])),
        tool_history=records,
        created_at=data.get("created_at", time.time()),
        parent_id=data.get("parent_id"),
    )


def save_snapshot(session: Session, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(snapshot_session(session), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return target


def load_snapshot(path: str | Path) -> Session:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return restore_session(data)
