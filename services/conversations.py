from __future__ import annotations

from typing import Any

from services.database import PlayerStore


def start_conversation(store: PlayerStore, npc_id: str) -> dict[str, Any]:
    return store.create_conversation(npc_id)


def get_or_start_conversation(store: PlayerStore, npc_id: str) -> dict[str, Any]:
    return store.latest_conversation(npc_id) or store.create_conversation(npc_id)


def get_conversation_history(store: PlayerStore, conversation_id: str, npc_id: str) -> list[dict[str, Any]]:
    return store.conversation_messages(conversation_id, npc_id)
