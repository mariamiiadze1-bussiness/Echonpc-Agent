"""Per-Streamlit-session, ephemeral memory store for guest play.

No disk, database, cache, or process-global player data is used here. Every
instance is bound to one Streamlit session_state mapping and one random guest ID.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, MutableMapping
from uuid import uuid4

from data_access import load_characters
from services.memory import retrieve_memories
from services.relationships import relationship_level, trust_delta_for_event, clamp_score

MAX_GUEST_TURNS = 20
MAX_GUEST_TURNS_PER_MINUTE = 4
MAX_GUEST_MESSAGE_CHARS = 1000


class GuestLimitError(ValueError):
    """A guest session reached its temporary usage limit."""


class GuestMemoryStore:
    """Temporary storage backed only by the current Streamlit WebSocket session."""

    is_guest = True

    def __init__(self, session_state: MutableMapping[str, Any], *, alias: str | None = None) -> None:
        self._state = session_state
        session = session_state.get("guest_session")
        if not isinstance(session, dict) or not session.get("guest_id"):
            session = self._new_session(alias)
            session_state["guest_session"] = session
        elif alias and not session.get("player_alias"):
            session["player_alias"] = _clean_alias(alias)
            session_state["guest_session"] = session
        self._session = session
        self.player_id = str(session["guest_id"])
        self._characters = set(load_characters())

    @staticmethod
    def _new_session(alias: str | None) -> dict[str, Any]:
        now = _now()
        return {
            "guest_id": str(uuid4()),
            "player_alias": _clean_alias(alias or "Wanderer"),
            "current_location": "World Map",
            "created_at": now,
            "npcs": {},
            "active_conversation_ids": {},
            "usage": {"turns": 0, "turn_timestamps": []},
        }

    @property
    def guest_id(self) -> str:
        return self.player_id

    @property
    def alias(self) -> str:
        return str(self._session.get("player_alias", "Wanderer"))

    def usage_counters(self) -> dict[str, int]:
        usage = self._session.get("usage", {})
        return {"turns": int(usage.get("turns", 0))}

    def set_alias(self, alias: str) -> str:
        clean = _clean_alias(alias)
        self._session["player_alias"] = clean
        self._save()
        return clean

    def set_location(self, location: str) -> None:
        self._session["current_location"] = str(location)[:80]
        self._save()

    def get_or_create_profile(self, default_alias: str = "Wanderer") -> dict[str, Any]:
        return {"player_id": self.player_id, "player_alias": self.alias or _clean_alias(default_alias)}

    def create_conversation(self, npc_id: str) -> dict[str, Any]:
        self._check_npc(npc_id)
        npc = self._npc(npc_id)
        now = _now()
        conversation_id = str(uuid4())
        conversation = {
            "conversation_id": conversation_id,
            "player_id": self.player_id,
            "npc_id": npc_id,
            "created_at": now,
            "last_activity_at": now,
            "messages": [],
        }
        npc["conversations"][conversation_id] = conversation
        self._session["active_conversation_ids"][npc_id] = conversation_id
        self._save()
        return _conversation_header(conversation)

    def latest_conversation(self, npc_id: str) -> dict[str, Any] | None:
        self._check_npc(npc_id)
        conversations = self._npc(npc_id)["conversations"].values()
        latest = max(conversations, key=lambda item: item["last_activity_at"], default=None)
        return _conversation_header(latest) if latest else None

    def active_conversation(self, npc_id: str) -> str | None:
        self._check_npc(npc_id)
        value = self._session["active_conversation_ids"].get(npc_id)
        return str(value) if value else None

    def conversation_messages(self, conversation_id: str, npc_id: str, limit: int = 40) -> list[dict[str, Any]]:
        conversation = self._conversation(conversation_id, npc_id)
        return deepcopy(conversation["messages"][-max(1, min(limit, 100)):])

    def get_conversation_history(self, conversation_id: str, npc_id: str, limit: int = 40) -> list[dict[str, Any]]:
        return self.conversation_messages(conversation_id, npc_id, limit)

    def insert_player_message(self, conversation_id: str, npc_id: str, turn_id: str, content: str) -> dict[str, Any]:
        clean = content.strip()
        if not clean or len(clean) > MAX_GUEST_MESSAGE_CHARS:
            raise ValueError("Guest messages must contain 1 to 1,000 characters.")
        conversation = self._conversation(conversation_id, npc_id)
        existing = next((m for m in conversation["messages"] if m.get("turn_id") == turn_id and m.get("role") == "user"), None)
        if existing:
            if existing["content"] != clean:
                raise ValueError("That guest turn ID is already used for another message.")
            return deepcopy(existing)
        self._check_rate_limit()
        record = _message_record(turn_id, "user", clean)
        conversation["messages"].append(record)
        conversation["last_activity_at"] = record["created_at"]
        usage = self._session["usage"]
        usage["turns"] = int(usage.get("turns", 0)) + 1
        usage["turn_timestamps"].append(record["created_at"])
        self._save()
        return deepcopy(record)

    def save_message(self, conversation_id: str, npc_id: str, turn_id: str, role: str, content: str) -> dict[str, Any]:
        if role == "user":
            return self.insert_player_message(conversation_id, npc_id, turn_id, content)
        if role != "assistant" or not content.strip() or len(content) > 1200:
            raise ValueError("Only bounded user or assistant messages can be saved.")
        conversation = self._conversation(conversation_id, npc_id)
        existing = next((m for m in conversation["messages"] if m.get("turn_id") == turn_id and m.get("role") == role), None)
        if existing:
            return deepcopy(existing)
        record = _message_record(turn_id, role, content.strip())
        conversation["messages"].append(record)
        conversation["last_activity_at"] = record["created_at"]
        self._save()
        return deepcopy(record)

    def assistant_for_turn(self, conversation_id: str, npc_id: str, turn_id: str, role: str = "assistant") -> dict[str, Any] | None:
        if role not in ("user", "assistant"):
            raise ValueError("Unknown message role.")
        conversation = self._conversation(conversation_id, npc_id)
        record = next((m for m in conversation["messages"] if m.get("turn_id") == turn_id and m.get("role") == role), None)
        return deepcopy(record) if record else None

    def get_memories(self, npc_id: str | None = None) -> list[dict[str, Any]]:
        if npc_id is not None:
            self._check_npc(npc_id)
            return deepcopy(self._npc(npc_id)["memories"])
        return [deepcopy(record) for key in sorted(self._characters) for record in self._npc(key)["memories"]]

    def list_memories(self, npc_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        records = self.get_memories(npc_id)
        records.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
        return records[:max(1, min(limit, 500))]

    def relevant_memories(self, npc_id: str, message: str, limit: int = 10) -> list[dict[str, Any]]:
        return retrieve_memories(self.get_memories(npc_id), message, limit=limit)

    def save_memory(self, npc_id: str, memory: dict[str, Any]) -> dict[str, Any]:
        self._check_npc(npc_id)
        record = deepcopy(memory)
        record.setdefault("memory_id", str(uuid4()))
        record["npc_id"] = npc_id
        record.setdefault("created_at", _now())
        record["updated_at"] = _now()
        record.setdefault("status", "reported")
        record.setdefault("importance", 0.5)
        record.setdefault("confidence", 0.5)
        self._npc(npc_id)["memories"].append(record)
        self._save()
        return deepcopy(record)

    def update_memory(self, npc_id: str, memory_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
        self._check_npc(npc_id)
        allowed = {"status", "importance", "confidence", "content", "memory_key"}
        if set(changes) - allowed:
            raise ValueError("Unsupported memory fields.")
        for item in self._npc(npc_id)["memories"]:
            if item["memory_id"] == memory_id:
                item.update(deepcopy(changes))
                item["updated_at"] = _now()
                self._save()
                return deepcopy(item)
        return None

    def get_relationship(self, npc_id: str) -> dict[str, Any]:
        self._check_npc(npc_id)
        relation = self._npc(npc_id)["relationship"]
        return deepcopy(relation)

    def update_relationship(self, npc_id: str, trust_score: int, event: dict[str, Any] | None = None) -> dict[str, Any]:
        self._check_npc(npc_id)
        relation = self._npc(npc_id)["relationship"]
        relation["trust_score"] = clamp_score(trust_score)
        relation["relationship_status"] = relationship_level(relation["trust_score"])
        relation["last_updated_at"] = _now()
        if event:
            self._npc(npc_id)["relationship_events"].append({
                "event_id": str(uuid4()), "npc_id": npc_id,
                "event_type": str(event.get("event_type", "")),
                "previous_trust_score": int(event.get("previous_trust_score", relation["trust_score"])),
                "trust_change": int(event.get("trust_change", 0)),
                "new_trust_score": relation["trust_score"],
                "supporting_evidence": str(event.get("supporting_evidence", ""))[:500],
                "created_at": relation["last_updated_at"],
            })
        self._save()
        return deepcopy(relation)

    def all_relationships(self) -> list[dict[str, Any]]:
        return [self.get_relationship(npc_id) for npc_id in sorted(self._characters)]

    def list_relationship_events(self, npc_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        targets = [npc_id] if npc_id else sorted(self._characters)
        for target in targets:
            self._check_npc(target)
        rows = [deepcopy(event) for target in targets for event in self._npc(target)["relationship_events"]]
        rows.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        return rows[:max(1, min(limit, 200))]

    def list_conversations(self, npc_id: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        targets = [npc_id] if npc_id else sorted(self._characters)
        for target in targets:
            self._check_npc(target)
        rows = [_conversation_header(item) for target in targets for item in self._npc(target)["conversations"].values()]
        rows.sort(key=lambda item: item["last_activity_at"], reverse=True)
        return rows[:max(1, min(limit, 100))]

    def commit_agent_turn(self, conversation_id: str, npc_id: str, turn_id: str, user_message: str,
                          assistant_message: str, memories: list[dict[str, Any]],
                          relationship_event: dict[str, Any] | None) -> dict[str, Any]:
        conversation = self._conversation(conversation_id, npc_id)
        user_record = self.assistant_for_turn(conversation_id, npc_id, turn_id, role="user")
        if not user_record or user_record["content"] != user_message:
            raise ValueError("The guest turn must match its source player message.")
        existing = self.assistant_for_turn(conversation_id, npc_id, turn_id)
        if existing:
            return {"success": True, "memories_saved": 0, "relationship_updated": False,
                    "relationship_score": self.get_relationship(npc_id)["trust_score"]}
        saved_count = 0
        for raw in memories[:3]:
            memory = self.save_memory(npc_id, raw)
            saved_count += 1
        relation = self.get_relationship(npc_id)
        updated = False
        if relationship_event:
            quote = str(relationship_event.get("evidence_quote", ""))
            event_type = str(relationship_event.get("event_type", ""))
            delta = trust_delta_for_event(event_type, quote, user_message)
            if delta:
                previous = int(relation["trust_score"])
                new_score = clamp_score(previous + delta)
                self.update_relationship(npc_id, new_score, {
                    "event_type": event_type, "previous_trust_score": previous,
                    "trust_change": new_score - previous, "supporting_evidence": quote,
                })
                updated = new_score != previous
        self.save_message(conversation_id, npc_id, turn_id, "assistant", assistant_message)
        return {"success": True, "memories_saved": saved_count, "relationship_updated": updated,
                "relationship_score": self.get_relationship(npc_id)["trust_score"]}

    def reset_memory(self) -> None:
        self._session["npcs"] = {}
        self._session["active_conversation_ids"] = {}
        self._session["usage"] = {"turns": 0, "turn_timestamps": []}
        self._save()

    def reset_all_game_data(self) -> None:
        self.reset_memory()

    def _check_rate_limit(self) -> None:
        usage = self._session.setdefault("usage", {"turns": 0, "turn_timestamps": []})
        timestamps = usage.setdefault("turn_timestamps", [])
        now = datetime.now(timezone.utc)
        recent = []
        for stamp in timestamps:
            try:
                moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                if (now - moment).total_seconds() < 60:
                    recent.append(stamp)
            except (TypeError, ValueError):
                continue
        usage["turn_timestamps"] = recent
        if int(usage.get("turns", 0)) >= MAX_GUEST_TURNS:
            raise GuestLimitError("This guest session has reached its conversation limit. Sign in for persistent play.")
        if len(recent) >= MAX_GUEST_TURNS_PER_MINUTE:
            raise GuestLimitError("Please wait a minute before sending another guest message.")

    def _npc(self, npc_id: str) -> dict[str, Any]:
        self._check_npc(npc_id)
        npc = self._session.setdefault("npcs", {}).get(npc_id)
        if npc is None:
            npc = {
                "conversations": {}, "memories": [],
                "relationship": {"player_id": self.player_id, "npc_id": npc_id,
                                 "trust_score": 50, "relationship_status": "Neutral", "last_updated_at": _now()},
                "relationship_events": [],
            }
            self._session["npcs"][npc_id] = npc
            self._save()
        return npc

    def _conversation(self, conversation_id: str, npc_id: str) -> dict[str, Any]:
        self._check_npc(npc_id)
        conversation = self._npc(npc_id)["conversations"].get(conversation_id)
        if not conversation or conversation.get("player_id") != self.player_id:
            raise PermissionError("That guest conversation is not available in this session.")
        return conversation

    def _check_npc(self, npc_id: str) -> None:
        if npc_id not in self._characters:
            raise ValueError("Unknown NPC.")

    def _save(self) -> None:
        self._state["guest_session"] = self._session


def _clean_alias(value: str) -> str:
    clean = " ".join(str(value).split())[:40]
    if len(clean) < 2 or any(ord(char) < 32 for char in clean):
        return "Wanderer"
    return clean


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _message_record(turn_id: str, role: str, content: str) -> dict[str, Any]:
    return {"message_id": str(uuid4()), "turn_id": turn_id, "role": role, "content": content, "created_at": _now()}


def _conversation_header(conversation: dict[str, Any] | None) -> dict[str, Any]:
    if conversation is None:
        return {}
    return {key: conversation[key] for key in ("conversation_id", "player_id", "npc_id", "created_at", "last_activity_at")}
