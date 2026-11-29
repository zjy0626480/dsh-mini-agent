"""The agent loop: model -> tool calls -> results -> model, until an answer."""

from __future__ import annotations

import json
import time
from typing import Any, Callable

from .llm import DeepSeekClient
from .session import Session, record_tool_call
from .tools.registry import ToolRegistry

EventHook = Callable[[str, dict[str, Any]], None]


class Agent:
    def __init__(
        self,
        client: DeepSeekClient,
        registry: ToolRegistry,
        session: Session,
        max_rounds: int = 8,
        on_event: EventHook | None = None,
    ) -> None:
        self.client = client
        self.registry = registry
        self.session = session
        self.max_rounds = max_rounds
        self.on_event = on_event

    def _emit(self, kind: str, payload: dict[str, Any]) -> None:
        if self.on_event:
            self.on_event(kind, payload)

    def ask(self, user_text: str) -> str:
        """Run one conversational turn and return the final assistant text."""
        self.session.messages.append({"role": "user", "content": user_text})

        for round_no in range(1, self.max_rounds + 1):
            self._emit("round", {"round": round_no})
            response = self.client.chat(
                self.session.messages, tools=self.registry.schemas()
            )
            calls = response.tool_calls

            if not calls:
                answer = response.content.strip() or "(模型没有返回内容)"
                self.session.messages.append({"role": "assistant", "content": answer})
                self._emit("answer", {"round": round_no, "text": answer})
                return answer

            self.session.messages.append(
                {
                    "role": "assistant",
                    "content": response.content or "",
                    "tool_calls": calls,
                }
            )

            for call in calls:
                function = call.get("function") or {}
                name = function.get("name", "")
                raw_args = function.get("arguments") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except json.JSONDecodeError:
                    args = {}
                if not isinstance(args, dict):
                    args = {}

                started = time.time()
                begin = time.perf_counter()
                result = self.registry.call(name, args)
                duration_ms = int((time.perf_counter() - begin) * 1000)
                record_tool_call(
                    self.session,
                    tool=name,
                    args=args,
                    result=result.content,
                    ok=result.ok,
                    started_at=started,
                    duration_ms=duration_ms,
                )
                self._emit(
                    "tool",
                    {
                        "name": name,
                        "args": args,
                        "ok": result.ok,
                        "duration_ms": duration_ms,
                    },
                )
                self.session.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", f"call_{round_no}"),
                        "content": result.content[:12000],
                    }
                )

        raise RuntimeError(
            f"已执行 {self.max_rounds} 轮工具调用仍未得到最终答案，请简化问题后重试。"
        )
