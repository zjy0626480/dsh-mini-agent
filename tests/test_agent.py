import unittest

from dsh.agent import Agent
from dsh.llm import LLMResponse
from dsh.session import create_session
from dsh.tools.base import ToolResult, ToolSpec
from dsh.tools.registry import ToolRegistry


class FakeClient:
    def __init__(self):
        self.calls = 0
        self.seen_messages = []

    def chat(self, messages, tools=None, model=None):
        self.calls += 1
        self.seen_messages.append(messages)
        if self.calls == 1:
            return LLMResponse(
                content="",
                tool_calls=[
                    {
                        "id": "call_1",
                        "function": {
                            "name": "web_search",
                            "arguments": '{"query": "python"}',
                        },
                    }
                ],
            )
        return LLMResponse(content="查到了。", tool_calls=[])


class AgentTests(unittest.TestCase):
    def test_agent_runs_tool_then_answers(self):
        registry = ToolRegistry()
        registry.register(
            ToolSpec(
                "web_search",
                "search",
                {"type": "object"},
                lambda query: ToolResult(True, f"results for {query}"),
            )
        )
        session = create_session("system")
        events = []
        client = FakeClient()
        agent = Agent(client, registry, session, on_event=lambda k, v: events.append(k))

        answer = agent.ask("python 是什么")
        self.assertEqual(answer, "查到了。")
        self.assertEqual(client.calls, 2)
        self.assertEqual(session.tool_history[0].args, {"query": "python"})
        self.assertEqual(session.tool_history[0].tool, "web_search")
        roles = [m["role"] for m in session.messages]
        self.assertEqual(roles, ["system", "user", "assistant", "tool", "assistant"])
        self.assertIn("tool", events)
        self.assertIn("results for python", session.messages[3]["content"])

    def test_agent_stops_at_max_rounds(self):
        class LoopClient:
            def chat(self, messages, tools=None, model=None):
                return LLMResponse(
                    content="",
                    tool_calls=[
                        {
                            "id": "c",
                            "function": {"name": "web_search", "arguments": "{}"},
                        }
                    ],
                )

        registry = ToolRegistry()
        registry.register(
            ToolSpec("web_search", "search", {"type": "object"}, lambda: ToolResult(True, "x"))
        )
        agent = Agent(LoopClient(), registry, create_session("s"), max_rounds=2)
        with self.assertRaises(RuntimeError):
            agent.ask("loop")


if __name__ == "__main__":
    unittest.main()
