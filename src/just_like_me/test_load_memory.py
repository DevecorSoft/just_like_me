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
        timestamp="2026-11-10T08:00:00.000Z",
        user_message="user message 1",
        assistant_response="assistant message 1"
      ),
      dict(
        session_id="5b792c28-0d4b-44db-b233-7da60d4a65d0",
        timestamp="2026-11-11T09:00:00.000Z",
        user_message="user message 2",
        assistant_response="assistant message 2"
      ),
      dict(
        session_id="e6827af0-c7b1-4544-a680-a645c67bf629",
        timestamp="2026-11-12T10:30:00.000Z",
        user_message="user message 1.1",
        assistant_response="assistant message 1.1"
      )
    )

    generator = context_aware_conversation_generator(turns)

    self.assertEqual(
      ("5b792c28-0d4b-44db-b233-7da60d4a65d0", [
        {"role": "user", "content": "user message 2", "timestamp": "2026-11-11T09:00:00.000Z"},
        {"role": "assistant", "content": "assistant message 2"}
      ], "2026-11-11T09:00:00.000Z"),
      next(generator))
    self.assertEqual(
      ("e6827af0-c7b1-4544-a680-a645c67bf629",
       [{"role": "user", "content": "user message 1", "timestamp": "2026-11-10T08:00:00.000Z"},
        {"role": "assistant", "content": "assistant message 1"},
        {"role": "user", "content": "user message 1.1", "timestamp": "2026-11-12T10:30:00.000Z"},
        {"role": "assistant", "content": "assistant message 1.1"}],
       "2026-11-12T10:30:00.000Z"),
      next(generator))

  @patch("just_like_me.load_memory.memory_checkpoint")
  @patch("just_like_me.load_memory.Hindsight")
  @patch("just_like_me.load_memory.connect")
  def test_run_memory_pipeline_passes_last_turn_timestamp(
    self, mock_connect, mock_hindsight, mock_checkpoint
  ):
    mock_checkpoint.read.return_value = "2026-11-01T00:00:00Z"
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [
      ("s1", "2026-11-10T08:00:00.000Z", "u1", "a1"),
      ("s1", "2026-11-12T10:30:00.123Z", "u2", "a2"),
    ]
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_connect.return_value = mock_conn
    mock_client = mock_hindsight.return_value

    run_memory_pipeline(max_turns_per_chunk=2)

    mock_client.retain.assert_called_once()
    kwargs = mock_client.retain.call_args.kwargs
    self.assertEqual(
      datetime(2026, 11, 12, 10, 30, 0, 123000, tzinfo=timezone.utc),
      kwargs["timestamp"],
    )
