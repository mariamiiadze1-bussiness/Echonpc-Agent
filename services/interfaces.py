"""Storage protocol shared by guest and authenticated NPC sessions."""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MemoryStore(Protocol):
    """The operations the shared NPC turn engine needs from a storage backend."""

    player_id: str
    is_guest: bool

    def get_memories(self, npc_id: str | None = None) -> list[dict[str, Any]]: ...
    def save_memory(self, npc_id: str, memory: dict[str, Any]) -> dict[str, Any]: ...
    def update_memory(self, npc_id: str, memory_id: str, changes: dict[str, Any]) -> dict[str, Any] | None: ...
    def get_conversation_history(self, conversation_id: str, npc_id: str, limit: int = 40) -> list[dict[str, Any]]: ...
    def save_message(self, conversation_id: str, npc_id: str, turn_id: str, role: str, content: str) -> dict[str, Any]: ...
    def get_relationship(self, npc_id: str) -> dict[str, Any]: ...
    def update_relationship(self, npc_id: str, trust_score: int, event: dict[str, Any] | None = None) -> dict[str, Any]: ...
    def reset_memory(self) -> None: ...

    # Additional methods used by the turn orchestrator and app views.
    def create_conversation(self, npc_id: str) -> dict[str, Any]: ...
    def latest_conversation(self, npc_id: str) -> dict[str, Any] | None: ...
    def conversation_messages(self, conversation_id: str, npc_id: str, limit: int = 40) -> list[dict[str, Any]]: ...
    def insert_player_message(self, conversation_id: str, npc_id: str, turn_id: str, content: str) -> dict[str, Any]: ...
    def assistant_for_turn(self, conversation_id: str, npc_id: str, turn_id: str, role: str = "assistant") -> dict[str, Any] | None: ...
    def relevant_memories(self, npc_id: str, message: str, limit: int = 10) -> list[dict[str, Any]]: ...
    def commit_agent_turn(self, conversation_id: str, npc_id: str, turn_id: str, user_message: str, assistant_message: str, memories: list[dict[str, Any]], relationship_event: dict[str, Any] | None) -> dict[str, Any]: ...
    def list_memories(self, npc_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]: ...
    def all_relationships(self) -> list[dict[str, Any]]: ...
    def list_relationship_events(self, npc_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]: ...
    def list_conversations(self, npc_id: str | None = None, limit: int = 30) -> list[dict[str, Any]]: ...


def get_character_profile(npc_id: str) -> dict[str, Any]:
    from data_access import load_characters
    try:
        return load_characters()[npc_id]
    except KeyError as exc:
        raise ValueError("Unknown NPC.") from exc


def get_player_profile(store: Any) -> dict[str, Any]:
    return store.get_or_create_profile()


def retrieve_memories(store: MemoryStore, npc_id: str, current_message: str) -> list[dict[str, Any]]:
    return store.relevant_memories(npc_id, current_message)


def get_conversation_history(store: MemoryStore, conversation_id: str, npc_id: str) -> list[dict[str, Any]]:
    return store.get_conversation_history(conversation_id, npc_id)


def get_relationship(store: MemoryStore, npc_id: str) -> dict[str, Any]:
    return store.get_relationship(npc_id)


def generate_npc_response(store: MemoryStore, npc_id: str, conversation_id: str, turn_id: str,
                          player_alias: str, message: str) -> dict[str, Any]:
    from agent.orchestrator import process_turn
    from data_access import load_characters
    result = process_turn(store, load_characters()[npc_id], conversation_id, npc_id, turn_id,
                          player_alias, message)
    return result.assistant_message


def update_player_memory(store: MemoryStore, *, conversation_id: str, npc_id: str, turn_id: str,
                         player_message: str, assistant_message: str,
                         validated_memories: list[dict[str, Any]],
                         validated_relationship_event: dict[str, Any] | None) -> dict[str, Any]:
    return store.commit_agent_turn(conversation_id, npc_id, turn_id, player_message,
                                   assistant_message, validated_memories, validated_relationship_event)


def reset_player_memory(store: MemoryStore) -> None:
    store.reset_memory()
