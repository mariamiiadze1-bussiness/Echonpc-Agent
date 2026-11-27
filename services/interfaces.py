"""Typed application-level tools used by the Streamlit views and agent."""
from __future__ import annotations

from typing import Any

from agent.orchestrator import process_turn
from data_access import load_characters
from services.database import PlayerStore


def get_character_profile(npc_id: str) -> dict[str, Any]:
    try:
        return load_characters()[npc_id]
    except KeyError as exc:
        raise ValueError(f"Unknown NPC: {npc_id}") from exc


def get_player_profile(store: PlayerStore) -> dict[str, Any]:
    return store.get_or_create_profile()


def retrieve_memories(store: PlayerStore, npc_id: str, current_message: str) -> list[dict[str, Any]]:
    return store.relevant_memories(npc_id, current_message)


def get_conversation_history(store: PlayerStore, conversation_id: str, npc_id: str) -> list[dict[str, Any]]:
    return store.conversation_messages(conversation_id, npc_id)


def get_relationship(store: PlayerStore, npc_id: str) -> dict[str, Any]:
    return store.get_relationship(npc_id)


def generate_npc_response(
    store: PlayerStore,
    npc_id: str,
    conversation_id: str,
    turn_id: str,
    player_alias: str,
    message: str,
) -> dict[str, Any]:
    result = process_turn(
        store=store,
        profile=get_character_profile(npc_id),
        conversation_id=conversation_id,
        npc_id=npc_id,
        turn_id=turn_id,
        player_alias=player_alias,
        player_message=message,
    )
    return result.assistant_message


def update_player_memory(
    store: PlayerStore,
    *,
    conversation_id: str,
    npc_id: str,
    turn_id: str,
    player_message: str,
    assistant_message: str,
    validated_memories: list[dict[str, Any]],
    validated_relationship_event: dict[str, Any] | None,
) -> dict[str, Any]:
    """Commit validated memories only as part of their source conversation turn."""
    return store.commit_agent_turn(
        conversation_id,
        npc_id,
        turn_id,
        player_message,
        assistant_message,
        validated_memories,
        validated_relationship_event,
    )


def reset_player_memory(store: PlayerStore) -> None:
    """Explicit, server-authorized reset of this verified player's game data."""
    store.reset_all_game_data()
