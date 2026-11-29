"""Command-line chat interface for the minimal agent."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .agent import Agent
from .config import settings_from_env
from .llm import DeepSeekClient
from .session import Session, create_session, fork_session, load_snapshot, save_snapshot
from .tools.registry import build_default_registry

BANNER = """dsh - 最小命令行智能体
输入问题开始聊天；输入 /help 查看命令，/exit 退出。"""

HELP = """命令：
  /help                显示本帮助
  /tools               列出可用工具
  /clear               清空当前会话消息（保留系统提示）
  /history             打印最近的消息
  /fork                分叉出一个独立会话并切换过去
  /snapshot [名称]     把会话快照写入 snapshots/ 目录
  /restore <文件路径>  从快照恢复会话
  /model <模型名>      临时切换模型
  /exit                退出"""


def _ensure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def _preview(text: str, width: int = 160) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= width else flat[:width] + "..."


def _handle_command(command: str, agent: Agent, snapshot_dir: Any) -> bool:
    """Return True when the command was handled, False when it was /exit."""
    parts = command.split(maxsplit=1)
    name = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if name in ("/help", "/?"):
        print(HELP)
    elif name == "/tools":
        for spec in agent.registry.specs():
            print(f"- {spec.name}: {spec.description}")
    elif name == "/clear":
        agent.session.messages = [
            {"role": "system", "content": agent.session.system_prompt}
        ]
        print("已清空会话消息。")
    elif name == "/history":
        for index, msg in enumerate(agent.session.messages):
            print(f"[{index}] {msg['role']}: {_preview(str(msg.get('content', '')))}")
        print(f"工具调用记录：{len(agent.session.tool_history)} 条")
    elif name == "/fork":
        child: Session = fork_session(agent.session)
        print(f"已分叉会话：{agent.session.id} -> {child.id}")
        agent.session = child
    elif name == "/snapshot":
        target = snapshot_dir / f"{arg or agent.session.id}.json"
        path = save_snapshot(agent.session, target)
        print(f"快照已保存：{path}")
    elif name == "/restore":
        if not arg:
            print("用法：/restore <快照文件路径>")
        else:
            agent.session = load_snapshot(arg)
            print(f"已恢复会话：{agent.session.id}")
    elif name == "/model":
        if not arg:
            print(f"当前模型：{agent.client.model}")
        else:
            agent.client.model = arg
            print(f"已切换模型：{arg}")
    elif name in ("/exit", "/quit"):
        return False
    else:
        print(f"未知命令：{name}，输入 /help 查看帮助。")
    return True


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8()
    parser = argparse.ArgumentParser(
        prog="dsh", description="带联网工具的最小命令行智能体"
    )
    parser.add_argument("question", nargs="*", help="单次提问；留空则进入交互聊天")
    parser.add_argument("--model", help="覆盖默认模型名")
    parser.add_argument("--max-rounds", type=int, help="单轮最多工具调用轮数")
    parser.add_argument("--snapshot-dir", help="快照目录")
    args = parser.parse_args(argv)

    try:
        settings = settings_from_env(
            model=args.model,
            max_rounds=args.max_rounds,
            snapshot_dir=args.snapshot_dir,
        )
    except RuntimeError as exc:
        print(f"[配置错误] {exc}", file=sys.stderr)
        return 2

    def on_event(kind: str, payload: dict[str, Any]) -> None:
        if kind == "tool":
            flag = "OK" if payload["ok"] else "FAIL"
            preview = _preview(str(payload["args"]), 100)
            print(f"  [tool {flag}] {payload['name']}({preview}) {payload['duration_ms']}ms")

    client = DeepSeekClient(
        api_key=settings.api_key,
        base_url=settings.base_url,
        model=settings.model,
        timeout=settings.timeout,
    )
    registry = build_default_registry(settings)
    session = create_session(settings.system_prompt)
    agent = Agent(
        client=client,
        registry=registry,
        session=session,
        max_rounds=settings.max_rounds,
        on_event=on_event,
    )

    if args.question:
        question = " ".join(args.question)
        try:
            print(agent.ask(question))
        except Exception as exc:
            print(f"[错误] {exc}", file=sys.stderr)
            return 1
        return 0

    print(BANNER)
    while True:
        try:
            line = input("dsh> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line.startswith("/"):
            if not _handle_command(line, agent, settings.snapshot_dir):
                break
            continue
        try:
            answer = agent.ask(line)
            print(f"\n{answer}\n")
        except Exception as exc:
            print(f"[错误] {exc}\n", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
