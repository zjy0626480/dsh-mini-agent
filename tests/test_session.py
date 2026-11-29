import json
import tempfile
import unittest
from pathlib import Path

from dsh.session import (
    create_session,
    fork_session,
    load_snapshot,
    record_tool_call,
    save_snapshot,
    snapshot_session,
)


class SessionTests(unittest.TestCase):
    def test_create_and_fork_are_independent(self):
        origin = create_session("system")
        origin.messages.append({"role": "user", "content": "question"})
        record_tool_call(
            origin,
            tool="web_search",
            args={"query": "python"},
            result="result",
            ok=True,
            started_at=1.0,
            duration_ms=12,
        )

        child = fork_session(origin)
        self.assertNotEqual(origin.id, child.id)
        self.assertEqual(child.parent_id, origin.id)
        child.messages.append({"role": "user", "content": "different"})
        child.tool_history.clear()

        self.assertEqual(len(origin.messages), 2)
        self.assertEqual(len(origin.tool_history), 1)
        self.assertEqual(len(child.messages), 3)
        self.assertEqual(len(child.tool_history), 0)

    def test_snapshot_roundtrip(self):
        session = create_session("system")
        record_tool_call(
            session,
            tool="web_fetch",
            args={"url": "https://example.com"},
            result="body",
            ok=False,
            started_at=2.0,
            duration_ms=3,
        )
        # The snapshot must survive a JSON encode/decode cycle.
        data = json.loads(json.dumps(snapshot_session(session)))
        with tempfile.TemporaryDirectory() as directory:
            path = save_snapshot(session, Path(directory) / "snapshot.json")
            restored = load_snapshot(path)
        self.assertEqual(restored.id, session.id)
        self.assertEqual(restored.messages, session.messages)
        self.assertEqual(restored.tool_history[0].tool, "web_fetch")
        self.assertEqual(data["tool_history"][0]["duration_ms"], 3)


if __name__ == "__main__":
    unittest.main()
