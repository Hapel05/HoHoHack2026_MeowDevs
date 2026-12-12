"""Append-only event log in SQLite. Each event holds the hash of the one before it."""

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any

from agentgate.contract import ZERO_HASH, Event, event_hash


def timestamp(moment: datetime | None = None) -> str:
    return (moment or datetime.now(UTC)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Audit:
    def __init__(self, path: str) -> None:
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, event TEXT NOT NULL)")

    def append(self, kind: str, reason: str, **fields: Any) -> Event:
        row = self._db.execute("SELECT event FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        last = json.loads(row[0]) if row else {"seq": 0, "hash": ZERO_HASH}
        event = {
            "session_id": None,
            "agent_id": None,
            "call_id": None,
            "tool": None,
            "decision": None,
            "rule": None,
            "reason_code": None,
            "would_block": False,
            "approval_id": None,
            "args_sha256": None,
            **fields,
            "seq": last["seq"] + 1,
            "ts": timestamp(),
            "kind": kind,
            "reason": reason,
            "prev_hash": last["hash"],
        }
        checked = Event.model_validate({**event, "hash": event_hash(event)})
        with self._db:
            self._db.execute("INSERT INTO events VALUES (?, ?)", (checked.seq, checked.model_dump_json()))
        return checked

    def latest(self, limit: int = 200) -> list[Event]:
        last = self._db.execute("SELECT max(seq) FROM events").fetchone()[0] or 0
        return self.after(max(0, last - limit), limit)

    def after(self, seq: int, limit: int = 200) -> list[Event]:
        rows = self._db.execute("SELECT event FROM events WHERE seq > ? ORDER BY seq LIMIT ?", (seq, limit))
        return [Event.model_validate_json(event) for (event,) in rows]
