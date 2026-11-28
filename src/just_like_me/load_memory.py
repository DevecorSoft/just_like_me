#!/usr/bin/env python3
import argparse
import json
import logging
import time
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path

from hindsight_client import Hindsight

from just_like_me import memory_checkpoint
from just_like_me.session_store_query import connect

logger = logging.getLogger(__name__)


def context_aware_conversation_generator(turns, max_turns_per_chunk=10):
  valid_turns = filter(
    lambda i: i["user_message"] is not None and i["assistant_response"] is not None,
    turns)

  valid_turns = sorted(valid_turns, key=lambda r: r["session_id"])
  for session_id, _group in groupby(valid_turns, lambda r: r["session_id"]):
    turn_group = list(_group)
    for i in range(0, len(turn_group), max_turns_per_chunk):
      chunk = turn_group[i: i + max_turns_per_chunk]
      messages = [
        msg
        for t in chunk
        for msg in (
          {"role": "user", "content": t["user_message"], "timestamp": t["timestamp"]},
          {"role": "assistant", "content": t["assistant_response"]},
        )
      ]
      document_id = f"session-{session_id}-turns-{chunk[0]['turn_index']}-{chunk[-1]['turn_index']}"
      last = chunk[-1]
      yield session_id, document_id, messages, last["timestamp"], last.get("project"), last.get("branch"), last.get("summary")


def run_memory_pipeline(max_turns_per_chunk):
  last_timestamp = memory_checkpoint.read()
  conn = connect()
  cursor = conn.cursor()
  cursor.execute("""
                 SELECT t.session_id, t.turn_index, t.timestamp, t.user_message, t.assistant_response,
                        s.repository, s.cwd, s.branch, s.summary
                 FROM turns t
                 LEFT JOIN sessions s ON t.session_id = s.id
                 WHERE t.timestamp > ?
                 ORDER BY t.timestamp ASC, t.turn_index ASC
                 """, (last_timestamp,))
  rows = map(
    lambda i: dict(
      session_id=i[0],
      turn_index=i[1],
      timestamp=i[2],
      user_message=i[3],
      assistant_response=i[4],
      project=i[5] or (Path(i[6]).name if i[6] else None),
      branch=i[7],
      summary=i[8],
    ),
    cursor.fetchall())
  conn.close()

  check_in_time = datetime.now(timezone.utc)

  messages_generator = context_aware_conversation_generator(rows,
                                                            max_turns_per_chunk)

  base_url = "http://localhost:8888"
  logger.info("Initializing Hindsight client: %s", base_url)
  memory_client = Hindsight(base_url=base_url, timeout=86400)
  bank_id = "just_like_me"
  pipeline_started_at = time.perf_counter()
  processed_batches = 0

  try:
    for batch_index, (session_id, document_id, messages, last_turn_ts, project, branch, summary) in enumerate(
      messages_generator,
      start=1
    ):
      batch_started_at = time.perf_counter()
      raw_messages = json.dumps(messages, ensure_ascii=False)
      tags = ["source:cron-pipeline", "env:work", "memory:history"]
      if project:
        tags.append(f"project:{project}")
      context = ", ".join(filter(None, [
        f"coding agent conversation, session {session_id}",
        f"project {project}" if project else None,
        f"branch {branch}" if branch else None,
        f"summary: {summary}" if summary else None,
      ]))
      logger.info(
        "Starting memory batch %d: document_id=%s messages_size=%s",
        batch_index,
        document_id,
        ", ".join([str(len(messages)), str(len(raw_messages))])
      )
      memory_client.retain(
        bank_id=bank_id,
        content=raw_messages,
        timestamp=datetime.fromisoformat(last_turn_ts) if last_turn_ts else None,
        context=context,
        document_id=document_id,
        entities=[{"text": project, "type": "project"}] if project else None,
        metadata={
          "source": "cron_memory_pipeline",
          "session_id": session_id
        },
        tags=tags,
        retain_async=False,
      )

      processed_batches = batch_index
      logger.info(
        "Completed memory batch %d in %.1fs: document_id=%s",
        batch_index,
        time.perf_counter() - batch_started_at,
        document_id
      )
  finally:
    memory_client.close()

  memory_checkpoint.check_in(check_in_time)
  logger.info(
    "Memory pipeline completed: batches=%d elapsed=%.1fs",
    processed_batches,
    time.perf_counter() - pipeline_started_at
  )


def main() -> None:
  parser = argparse.ArgumentParser(description="Load conversation history into memory store")
  parser.add_argument(
    "--max-turns-per-chunk",
    type=int,
    default=6,
    help="Maximum number of turns to process in one memory batch (default: 6)",
  )
  args = parser.parse_args()

  logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
  )
  run_memory_pipeline(max_turns_per_chunk=args.max_turns_per_chunk)


if __name__ == "__main__":
  main()
