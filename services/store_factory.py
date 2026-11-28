"""Select a memory backend only from the verified current application mode."""
from __future__ import annotations

from typing import Any, MutableMapping

from services.authentication import VerifiedPlayer, is_verified_player
from services.database import SupabaseMemoryStore
from services.guest_memory import GuestMemoryStore
from services.interfaces import MemoryStore


def select_memory_store(identity: VerifiedPlayer | None, session_state: MutableMapping[str, Any]) -> MemoryStore | None:
    if identity is not None:
        if not is_verified_player(identity):
            raise PermissionError("A verified Supabase identity is required for persistent storage.")
        return SupabaseMemoryStore(identity)
    if session_state.get("guest_session"):
        return GuestMemoryStore(session_state)
    return None
