from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import MagicMock, patch

from just_like_me.load_memory import (
  context_aware_conversation_generator,
  run_memory_pipeline,
)


class Test(TestCase):
  def test_context_aware_conversation_generator(self):
    turns = (
      dict(
        session_id="e6827af0-c7b1-4544-a680-a645c67bf629",
        turn_index=0,
        timestamp="2026-11-10T08:00:00.000Z",
        user_message="user message 1",
        assistant_response="assistant message 1",
        project="OTR-Germany/handover",
      ),
      dict(
        session_id="5b792c28-0d4b-44db-b233-7da60d4a65d0",
        turn_index=0,
        timestamp="2026-11-11T09:00:00.000Z",
        user_message="user message 2",
        assistant_response="assistant message 2",
        project="briefly",
      ),
      dict(
        session_id="e6827af0-c7b1-4544-a680-a645c67bf629",
        turn_index=1,
        timestamp="2026-11-12T10:30:00.000Z",
        user_message="user message 1.1",
        assistant_response="assistant message 1.1",
        project="OTR-Germany/handover",
      ),
    )

    generator = context_aware_conversation_generator(turns)

    self.assertEqual(
      (
        "5b792c28-0d4b-44db-b233-7da60d4a65d0",
        "session-5b792c28-0d4b-44db-b233-7da60d4a65d0-turns-0-0",
        [
          {"role": "user", "content": "user message 2", "timestamp": "2026-11-11T09:00:00.000Z"},
          {"role": "assistant", "content": "assistant message 2"},
        ],
        "2026-11-11T09:00:00.000Z",
        "briefly",
        None,
        None,
      ),
      next(generator),
    )
    self.assertEqual(
      (
        "e6827af0-c7b1-4544-a680-a645c67bf629",
        "session-e6827af0-c7b1-4544-a680-a645c67bf629-turns-0-1",
        [
          {"role": "user", "content": "user message 1", "timestamp": "2026-11-10T08:00:00.000Z"},
          {"role": "assistant", "content": "assistant message 1"},
          {"role": "user", "content": "user message 1.1", "timestamp": "2026-11-12T10:30:00.000Z"},
          {"role": "assistant", "content": "assistant message 1.1"},
        ],
        "2026-11-12T10:30:00.000Z",
        "OTR-Germany/handover",
        None,
        None,
      ),
      next(generator),
    )

  @patch("just_like_me.load_memory.memory_checkpoint")
  @patch("just_like_me.load_memory.Hindsight")
  @patch("just_like_me.load_memory.connect")
  def test_run_memory_pipeline(self, mock_connect, mock_hindsight, mock_checkpoint):
    mock_checkpoint.read.return_value = "2026-11-01T00:00:00Z"
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [
      ("s1", 0, "2026-11-10T08:00:00.000Z", "u1", "a1", "OTR-Germany/handover", "/tmp/handover", "main", "Auth 401"),
      ("s1", 1, "2026-11-12T10:30:00.123Z", "u2", "a2", "OTR-Germany/handover", "/tmp/handover", "main", "Auth 401"),
      ("s1", 2, "2026-11-12T11:00:00.000Z", "u3", "a3", None, "/tmp/briefly", None, None),
    ]
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_connect.return_value = mock_conn
    mock_client = mock_hindsight.return_value

    run_memory_pipeline(max_turns_per_chunk=2)

    self.assertEqual(2, mock_client.retain.call_count)
    c0, c1 = [c.kwargs for c in mock_client.retain.call_args_list]
    self.assertEqual("session-s1-turns-0-1", c0["document_id"])
    self.assertEqual(datetime(2026, 11, 12, 10, 30, 0, 123000, tzinfo=timezone.utc), c0["timestamp"])
    self.assertIn("project:OTR-Germany/handover", c0["tags"])
    self.assertEqual([{"text": "OTR-Germany/handover", "type": "project"}], c0["entities"])
    self.assertEqual(
      "coding agent conversation, session s1, project OTR-Germany/handover, branch main, summary: Auth 401",
      c0["context"],
    )
    self.assertEqual("session-s1-turns-2-2", c1["document_id"])
    self.assertIn("project:briefly", c1["tags"])
    self.assertEqual([{"text": "briefly", "type": "project"}], c1["entities"])
