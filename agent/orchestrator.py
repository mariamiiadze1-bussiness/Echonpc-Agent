from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any, Callable

from agent.groq_client import StructuredOutputUnavailable, generate_structured_turn, generate_text_reply
from agent.memory_extractor import approved_memory_payloads
from agent.prompts import build_messages
from agent.schemas import AgentOutputError, EvidenceKind, NPCTurn, RelationshipEventType, RelationshipProposal, parse_agent_output
from services.database import DatabaseUnavailable
from services.relationships import direct_relationship_event

MAX_PLAYER_MESSAGE = 1000
logger = logging.getLogger("echonpc.agent.orchestrator")


@dataclass(frozen=True)
class PreparedTurn:
    output: NPCTurn
    memories: list[dict[str, Any]]
    relationship_event: dict[str, Any] | None


def validate_player_message(message: str) -> str:
    clean = message.strip()
    if not clean:
        raise ValueError("Write a message before sending.")
    if len(clean) > MAX_PLAYER_MESSAGE:
        raise ValueError("Keep your message under 1,000 characters.")
    return clean


def prepare_turn(
    profile: dict[str, Any],
    player_alias: str,
    player_message: str,
    recent_history: list[dict[str, Any]],
    memories: list[dict[str, Any]],
    relationship: dict[str, Any],
) -> PreparedTurn:
    clean = validate_player_message(player_message)
    messages = build_messages(profile, player_alias, clean, recent_history, memories, relationship)
    try:
        raw = generate_structured_turn(messages)
        output = parse_agent_output(raw, clean)
    except (StructuredOutputUnavailable, AgentOutputError) as exc:
        logger.warning("Combined NPC turn output was unusable (%s); retrying as dialogue-only", type(exc).__name__)
        reply = generate_text_reply(messages)
        output = NPCTurn(
            reply=reply,
            memories=[],
            relationship_event=RelationshipProposal(
                event_type=RelationshipEventType.NONE,
                evidence_kind=EvidenceKind.NONE,
                evidence_quote="",
            ),
        )
    stored_memories = approved_memory_payloads(output, clean)
    relation = direct_relationship_event(output, clean)
    return PreparedTurn(output=output, memories=stored_memories, relationship_event=relation)


@dataclass(frozen=True)
class TurnResult:
    assistant_message: dict[str, Any]
    memories_saved: int
    relationship_updated: bool
    relationship_score: int | None
    prepared: PreparedTurn | None = None


def process_turn(
    store: Any,
    profile: dict[str, Any],
    conversation_id: str,
    npc_id: str,
    turn_id: str,
    player_alias: str,
    player_message: str,
    prepared: PreparedTurn | None = None,
    on_prepared: Callable[[PreparedTurn], None] | None = None,
) -> TurnResult:
    """Persist the player message, generate grounded output and commit one turn atomically."""
    clean = validate_player_message(player_message)
    store.insert_player_message(conversation_id, npc_id, turn_id, clean)
    existing = store.assistant_for_turn(conversation_id, npc_id, turn_id)
    if existing:
        return TurnResult(existing, 0, False, None, prepared)

    if prepared is None:
        all_messages = store.conversation_messages(conversation_id, npc_id, limit=40)
        history = [item for item in all_messages if item.get("turn_id") != turn_id]
        memories = store.relevant_memories(npc_id, clean, limit=10)
        relationship = store.get_relationship(npc_id)
        prepared = prepare_turn(profile, player_alias, clean, history, memories, relationship)
    if on_prepared:
        on_prepared(prepared)

    saved = store.commit_agent_turn(
        conversation_id, npc_id, turn_id, clean, prepared.output.reply,
        prepared.memories, prepared.relationship_event,
    )
    assistant = store.assistant_for_turn(conversation_id, npc_id, turn_id)
    if not assistant:
        raise DatabaseUnavailable("The response could not be confirmed in storage. Please retry the same turn.")
    return TurnResult(
        assistant_message=assistant,
        memories_saved=int(saved.get("memories_saved", 0) or 0),
        relationship_updated=bool(saved.get("relationship_updated", False)),
        relationship_score=saved.get("relationship_score"),
        prepared=prepared,
    )
