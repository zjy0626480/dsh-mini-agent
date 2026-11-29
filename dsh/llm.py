"""DeepSeek chat-completions client using the OpenAI-compatible endpoint."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import requests


@dataclass
class LLMResponse:
    content: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


class DeepSeekClient:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float = 30.0,
    ) -> None:
        self.model = model
        self.timeout = timeout
        self.endpoint = base_url.rstrip("/") + "/chat/completions"
        self._http = requests.Session()
        self._http.headers.update(
            {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
        )

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "temperature": 0.2,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        try:
            response = self._http.post(
                self.endpoint, json=payload, timeout=self.timeout
            )
        except requests.RequestException as exc:
            raise RuntimeError(f"无法连接大模型接口：{exc}") from exc

        if response.status_code >= 400:
            raise RuntimeError(
                f"大模型接口返回 HTTP {response.status_code}: {response.text[:400]}"
            )
        try:
            data = response.json()
            message = data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError) as exc:
            raise RuntimeError(f"大模型返回格式异常：{response.text[:400]}") from exc

        return LLMResponse(
            content=message.get("content") or "",
            tool_calls=message.get("tool_calls") or [],
            raw=data,
        )
