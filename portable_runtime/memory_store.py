"""Player-scoped memory stores for exported NPCs; uses only SQLite and stdlib."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class InMemoryStore:
    """Temporary store with the same player/NPC separation as SQLiteMemoryStore."""

    def __init__(self) -> None:
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._init_schema()

    def close(self) -> None:
        self._db.close()

    def reset_player(self, player_id: str) -> None:
        with self._db:
            for table in ("messages", "memories", "relationships"):
                self._db.execute(f"delete from {table} where player_id=?", (player_id,))

    def get_turn(self, player_id: str, npc_id: str, turn_id: str) -> dict[str, Any] | None:
        row = self._db.execute(
            "select role, content, created_at from messages where player_id=? and npc_id=? and turn_id=? and role='assistant'",
            (_required(player_id, "player_id"), _required(npc_id, "npc_id"), _required(turn_id, "turn_id")),
        ).fetchone()
        return dict(row) if row else None

    def begin_turn(self, player_id: str, npc_id: str, turn_id: str, user_message: str) -> None:
        values = (_required(player_id, "player_id"), _required(npc_id, "npc_id"),
                  _required(turn_id, "turn_id"), str(user_message))
        with self._db:
            row = self._db.execute(
                "select content from messages where player_id=? and npc_id=? and turn_id=? and role='user'",
                values[:3],
            ).fetchone()
            if row and row[0] != values[3]:
                raise ValueError("This turn ID is already associated with a different message.")
            self._db.execute(
                "insert or ignore into messages (player_id,npc_id,turn_id,role,content,created_at) values (?,?,?,'user',?,?)",
                (*values, _now()),
            )

    def get_history(self, player_id: str, npc_id: str, limit: int = 16) -> list[dict[str, Any]]:
        rows = self._db.execute(
            "select turn_id, role, content, created_at from messages where player_id=? and npc_id=? order by rowid desc limit ?",
            (_required(player_id, "player_id"), _required(npc_id, "npc_id"), max(1, min(int(limit), 100))),
        ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def get_memories(self, player_id: str, npc_id: str, limit: int = 30) -> list[dict[str, Any]]:
        rows = self._db.execute(
            "select memory_id, memory_type, memory_key, summary, evidence_quote, status, created_at from memories "
            "where player_id=? and npc_id=? order by created_at desc limit ?",
            (_required(player_id, "player_id"), _required(npc_id, "npc_id"), max(1, min(int(limit), 100))),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_relationship(self, player_id: str, npc_id: str, initial_score: int = 50) -> dict[str, Any]:
        player_id, npc_id = _required(player_id, "player_id"), _required(npc_id, "npc_id")
        row = self._db.execute("select trust_score, relationship_status, updated_at from relationships where player_id=? and npc_id=?", (player_id, npc_id)).fetchone()
        if row is None:
            score = max(0, min(100, int(initial_score)))
            status = _relationship_status(score)
            with self._db:
                self._db.execute("insert or ignore into relationships values (?, ?, ?, ?, ?)", (player_id, npc_id, score, status, _now()))
            return self.get_relationship(player_id, npc_id, score)
        return {"player_id": player_id, "npc_id": npc_id, "trust_score": row[0], "relationship_status": row[1], "updated_at": row[2]}

    def commit_turn(self, *, player_id: str, npc_id: str, turn_id: str, user_message: str,
                    assistant_message: str, memories: list[dict[str, Any]], relationship: dict[str, Any]) -> dict[str, Any]:
        player_id, npc_id = _required(player_id, "player_id"), _required(npc_id, "npc_id")
        turn_id = _required(turn_id, "turn_id")
        with self._db:
            self._db.execute(
                "insert or ignore into messages (player_id,npc_id,turn_id,role,content,created_at) values (?,?,?,?,?,?)",
                (player_id, npc_id, turn_id, "assistant", assistant_message, _now()),
            )
            saved = 0
            for item in memories:
                quote = str(item["evidence_quote"])
                kind = str(item["memory_type"])
                digest = hashlib.sha256(f"{kind}\0{quote.casefold()}".encode()).hexdigest()
                cur = self._db.execute(
                    "insert or ignore into memories (memory_id,player_id,npc_id,memory_type,memory_key,summary,evidence_quote,status,content_hash,created_at) "
                    "values (?,?,?,?,?,?,?,?,?,?)",
                    (str(uuid.uuid4()), player_id, npc_id, kind, str(item["memory_key"]), str(item["summary"]), quote,
                     str(item.get("status", "reported")), digest, _now()),
                )
                saved += max(0, cur.rowcount)
            if relationship.get("changed"):
                score = max(0, min(100, int(relationship["trust_score"])))
                self._db.execute(
                    "insert into relationships (player_id,npc_id,trust_score,relationship_status,updated_at) values (?,?,?,?,?) "
                    "on conflict(player_id,npc_id) do update set trust_score=excluded.trust_score, relationship_status=excluded.relationship_status, updated_at=excluded.updated_at",
                    (player_id, npc_id, score, _relationship_status(score), _now()),
                )
            current = self.get_relationship(player_id, npc_id, int(relationship.get("trust_score", 50)))
        return {"memories_saved": saved, "relationship": current}

    def _init_schema(self) -> None:
        self._db.row_factory = sqlite3.Row
        self._db.executescript(_SCHEMA)


class SQLiteMemoryStore(InMemoryStore):
    """Local persistent demonstration store partitioned by player and NPC."""

    def __init__(self, path: str | Path = "./npc_memory.sqlite3") -> None:
        self.path = str(path)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._init_schema()

    def reset_player(self, player_id: str) -> None:
        with self._lock, self._db:
            for table in ("messages", "memories", "relationships"):
                self._db.execute(f"delete from {table} where player_id=?", (_required(player_id, "player_id"),))

    def get_turn(self, player_id: str, npc_id: str, turn_id: str) -> dict[str, Any] | None:
        with self._lock:
            return super().get_turn(player_id, npc_id, turn_id)

    def begin_turn(self, player_id: str, npc_id: str, turn_id: str, user_message: str) -> None:
        with self._lock:
            return super().begin_turn(player_id, npc_id, turn_id, user_message)

    def commit_turn(self, **kwargs: Any) -> dict[str, Any]:
        with self._lock:
            return super().commit_turn(**kwargs)

    def get_history(self, player_id: str, npc_id: str, limit: int = 16) -> list[dict[str, Any]]:
        with self._lock:
            return super().get_history(player_id, npc_id, limit)

    def get_memories(self, player_id: str, npc_id: str, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock:
            return super().get_memories(player_id, npc_id, limit)

    def get_relationship(self, player_id: str, npc_id: str, initial_score: int = 50) -> dict[str, Any]:
        with self._lock:
            return super().get_relationship(player_id, npc_id, initial_score)


def _required(value: str, label: str) -> str:
    clean = str(value).strip()
    if not clean or len(clean) > 200:
        raise ValueError(f"{label} must contain 1 to 200 characters.")
    return clean


def _relationship_status(score: int) -> str:
    if score < 20:
        return "Hostile"
    if score < 40:
        return "Distrustful"
    if score < 60:
        return "Neutral"
    if score < 80:
        return "Friendly"
    return "Trusted"


_SCHEMA = """
create table if not exists messages (
    player_id text not null, npc_id text not null, turn_id text not null,
    role text not null check(role in ('user','assistant')), content text not null, created_at text not null,
    primary key(player_id,npc_id,turn_id,role)
);
create table if not exists memories (
    memory_id text primary key, player_id text not null, npc_id text not null,
    memory_type text not null, memory_key text not null, summary text not null,
    evidence_quote text not null, status text not null, content_hash text not null,
    created_at text not null, unique(player_id,npc_id,memory_type,content_hash)
);
create table if not exists relationships (
    player_id text not null, npc_id text not null, trust_score integer not null check(trust_score between 0 and 100),
    relationship_status text not null, updated_at text not null, primary key(player_id,npc_id)
);
"""
