from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from supabase import Client, create_client

from data_access import load_characters
from services.authentication import VerifiedPlayer, is_verified_player
from services.configuration import setting


class DatabaseUnavailable(RuntimeError):
    """A sanitized storage error; raw API errors may contain request details."""


def server_database_client() -> Client:
    url = setting("SUPABASE_URL")
    key = setting("SUPABASE_SECRET_KEY") or setting("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise DatabaseUnavailable("Persistent storage is not configured. Set the Supabase URL and server secret in Streamlit secrets.")
    try:
        return create_client(url, key)
    except Exception as exc:
        raise DatabaseUnavailable("Persistent storage could not be initialized. Check the Supabase server configuration.") from exc


class PlayerStore:
    """Server-side data facade bound to a Supabase-verified Auth UUID.

    Never accept a player ID from a widget, URL, email address or model output.
    Construct this store only with the identity returned by verify_session().
    """

    def __init__(self, player: VerifiedPlayer, client: Client | None = None) -> None:
        if not is_verified_player(player) or not player.user_id:
            raise PermissionError("A verified Supabase player is required.")
        self._player = player
        self._client = client or server_database_client()
        self._npc_ids = set(load_characters())

    @property
    def player_id(self) -> str:
        return self._player.user_id

    def _execute(self, query: Any) -> Any:
        try:
            return query.execute()
        except Exception as exc:
            raise DatabaseUnavailable("Supabase could not complete the data operation. Check the project setup and retry.") from exc

    def get_or_create_profile(self, default_alias: str = "Wanderer") -> dict[str, Any]:
        rows = self._execute(self._client.table("player_profiles").select("player_id,player_alias,created_at,last_activity_at")
                             .eq("player_id", self.player_id).limit(1)).data or []
        if rows:
            self._execute(self._client.table("player_profiles").update({"last_activity_at": _utc_now()}).eq("player_id", self.player_id))
            return rows[0]
        self._execute(self._client.table("player_profiles").upsert(
            {"player_id": self.player_id, "player_alias": default_alias}, on_conflict="player_id", ignore_duplicates=True))
        rows = self._execute(self._client.table("player_profiles").select("player_id,player_alias,created_at,last_activity_at")
                             .eq("player_id", self.player_id).limit(1)).data or []
        if not rows:
            raise DatabaseUnavailable("The player profile could not be created.")
        return rows[0]

    def update_alias(self, alias: str) -> dict[str, Any]:
        clean = alias.strip()
        if len(clean) < 2 or len(clean) > 40 or any(ord(c) < 32 for c in clean):
            raise ValueError("Use an alias from 2 to 40 characters without control characters.")
        rows = self._execute(self._client.table("player_profiles").update({"player_alias": clean, "last_activity_at": _utc_now()})
                             .eq("player_id", self.player_id).select("player_id,player_alias,created_at,last_activity_at")).data or []
        if not rows:
            raise DatabaseUnavailable("The player profile could not be updated.")
        return rows[0]

    def create_conversation(self, npc_id: str) -> dict[str, Any]:
        self._check_npc(npc_id)
        rows = self._execute(self._client.table("conversations").insert({"player_id": self.player_id, "npc_id": npc_id})
                             .select("conversation_id,player_id,npc_id,created_at,last_activity_at")).data or []
        if not rows:
            raise DatabaseUnavailable("A new conversation could not be created.")
        return rows[0]

    def latest_conversation(self, npc_id: str) -> dict[str, Any] | None:
        self._check_npc(npc_id)
        rows = self._execute(self._client.table("conversations").select("conversation_id,player_id,npc_id,created_at,last_activity_at")
                             .eq("player_id", self.player_id).eq("npc_id", npc_id)
                             .order("last_activity_at", desc=True).limit(1)).data or []
        return rows[0] if rows else None

    def list_conversations(self, npc_id: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        query = self._client.table("conversations").select("conversation_id,player_id,npc_id,created_at,last_activity_at")
        query = query.eq("player_id", self.player_id)
        if npc_id:
            self._check_npc(npc_id)
            query = query.eq("npc_id", npc_id)
        return self._execute(query.order("last_activity_at", desc=True).limit(max(1, min(limit, 100)))).data or []

    def conversation_messages(self, conversation_id: str, npc_id: str, limit: int = 40) -> list[dict[str, Any]]:
        self._check_conversation(conversation_id, npc_id)
        rows = self._execute(self._client.table("messages").select("message_id,turn_id,role,content,created_at")
                             .eq("player_id", self.player_id).eq("npc_id", npc_id)
                             .eq("conversation_id", conversation_id).order("created_at", desc=True)
                             .limit(max(1, min(limit, 100)))).data or []
        return list(reversed(rows))

    def insert_player_message(self, conversation_id: str, npc_id: str, turn_id: str, content: str) -> dict[str, Any]:
        self._check_conversation(conversation_id, npc_id)
        if len(content) > 1000 or not content.strip():
            raise ValueError("Player messages must contain 1 to 1,000 characters.")
        try:
            self._execute(self._client.table("messages").insert({
                "player_id": self.player_id, "npc_id": npc_id, "conversation_id": conversation_id,
                "turn_id": turn_id, "role": "user", "content": content.strip(),
            }))
        except DatabaseUnavailable:
            existing = self.assistant_for_turn(conversation_id, npc_id, turn_id, role="user")
            if not existing or existing.get("content") != content.strip():
                raise
        record = self.assistant_for_turn(conversation_id, npc_id, turn_id, role="user")
        if not record or record.get("content") != content.strip():
            raise DatabaseUnavailable("The message could not be safely saved. Please retry.")
        return record

    def assistant_for_turn(self, conversation_id: str, npc_id: str, turn_id: str, role: str = "assistant") -> dict[str, Any] | None:
        if role not in ("user", "assistant"):
            raise ValueError("Unknown message role.")
        self._check_conversation(conversation_id, npc_id)
        rows = self._execute(self._client.table("messages").select("message_id,turn_id,role,content,created_at")
                             .eq("player_id", self.player_id).eq("npc_id", npc_id)
                             .eq("conversation_id", conversation_id).eq("turn_id", turn_id)
                             .eq("role", role).limit(1)).data or []
        return rows[0] if rows else None

    def relevant_memories(self, npc_id: str, message: str, limit: int = 10) -> list[dict[str, Any]]:
        from services.memory import retrieve_memories
        self._check_npc(npc_id)
        rows = self._execute(self._client.table("memories").select(
            "memory_id,npc_id,memory_type,memory_key,content,importance,confidence,status,created_at,updated_at")
            .eq("player_id", self.player_id).eq("npc_id", npc_id)
            .in_("status", ["reported", "reported_open", "reported_in_progress", "reported_fulfilled",
                            "reported_broken", "reported_partial", "reported_completed", "reported_abandoned",
                            "reported_withdrawn", "disputed"])
            .order("updated_at", desc=True).limit(80)).data or []
        return retrieve_memories(rows, message, limit=limit)

    def list_memories(self, npc_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        query = self._client.table("memories").select(
            "memory_id,npc_id,memory_type,memory_key,content,importance,confidence,status,created_at,updated_at")
        query = query.eq("player_id", self.player_id)
        if npc_id:
            self._check_npc(npc_id)
            query = query.eq("npc_id", npc_id)
        return self._execute(query.order("updated_at", desc=True).limit(max(1, min(limit, 500)))).data or []

    def get_relationship(self, npc_id: str) -> dict[str, Any]:
        self._check_npc(npc_id)
        rows = self._execute(self._client.table("relationships").upsert(
            {"player_id": self.player_id, "npc_id": npc_id, "trust_score": 50},
            on_conflict="player_id,npc_id", ignore_duplicates=True).select(
                "player_id,npc_id,trust_score,relationship_status,last_updated_at")).data or []
        if not rows:
            rows = self._execute(self._client.table("relationships").select(
                "player_id,npc_id,trust_score,relationship_status,last_updated_at")
                .eq("player_id", self.player_id).eq("npc_id", npc_id).limit(1)).data or []
        if not rows:
            raise DatabaseUnavailable("The relationship record could not be loaded.")
        return rows[0]

    def all_relationships(self) -> list[dict[str, Any]]:
        return self._execute(self._client.table("relationships").select(
            "player_id,npc_id,trust_score,relationship_status,last_updated_at")
            .eq("player_id", self.player_id).order("npc_id")).data or []

    def list_relationship_events(self, npc_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        query = self._client.table("relationship_events").select(
            "event_id,npc_id,event_type,previous_trust_score,trust_change,new_trust_score,supporting_evidence,created_at")
        query = query.eq("player_id", self.player_id)
        if npc_id:
            self._check_npc(npc_id)
            query = query.eq("npc_id", npc_id)
        return self._execute(query.order("created_at", desc=True).limit(max(1, min(limit, 200)))).data or []

    def commit_agent_turn(
        self,
        conversation_id: str,
        npc_id: str,
        turn_id: str,
        user_message: str,
        assistant_message: str,
        memories: list[dict[str, Any]],
        relationship_event: dict[str, Any] | None,
    ) -> dict[str, Any]:
        self._check_conversation(conversation_id, npc_id)
        params = {
            "p_player_id": self.player_id,
            "p_npc_id": npc_id,
            "p_conversation_id": conversation_id,
            "p_turn_id": turn_id,
            "p_user_message": user_message,
            "p_assistant_message": assistant_message,
            "p_memories": memories,
            "p_relationship_event": relationship_event,
        }
        response = self._execute(self._client.rpc("save_agent_turn", params))
        return response.data if isinstance(response.data, dict) else {"result": response.data}

    def reset_all_game_data(self) -> None:
        self._execute(self._client.rpc("reset_player_game_data", {"p_player_id": self.player_id}))

    def _check_npc(self, npc_id: str) -> None:
        if npc_id not in self._npc_ids:
            raise ValueError("Unknown NPC.")

    def _check_conversation(self, conversation_id: str, npc_id: str) -> None:
        self._check_npc(npc_id)
        rows = self._execute(self._client.table("conversations").select("conversation_id")
                             .eq("conversation_id", conversation_id).eq("player_id", self.player_id)
                             .eq("npc_id", npc_id).limit(1)).data or []
        if not rows:
            raise PermissionError("That conversation is not available to this player and NPC.")


class SupabaseMemoryStore(PlayerStore):
    """Explicit store name used by mode selection; inherits verified-player scoping."""

    is_guest = False

    def reset_memory(self) -> None:
        self.reset_all_game_data()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
