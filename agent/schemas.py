from __future__ import annotations

from enum import Enum
import json
import logging
import re

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

logger = logging.getLogger("echonpc.agent.validation")


class MemoryType(str, Enum):
    PLAYER_IDENTITY = "player_identity"
    CONVERSATION = "conversation"
    DECISION = "decision"
    PROMISE = "promise"
    PROMISE_FULFILLED = "promise_fulfilled"
    PROMISE_BROKEN = "promise_broken"
    QUEST = "quest"
    TRANSACTION = "transaction"
    DEBT = "debt"
    KINDNESS = "kindness"
    LOYALTY = "loyalty"
    BETRAYAL = "betrayal"
    SECRET = "secret"
    DISCOVERY = "discovery"
    RELATIONSHIP_HISTORY = "relationship_history"


class ProposedStatus(str, Enum):
    UNKNOWN = "unknown"
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    FULFILLED = "fulfilled"
    BROKEN = "broken"
    PARTIAL = "partial"
    COMPLETED = "completed"
    ABANDONED = "abandoned"
    WITHDRAWN = "withdrawn"


class RelationshipEventType(str, Enum):
    NONE = "none"
    UNAUTHORIZED_ACCESS_ATTEMPT = "unauthorized_access_attempt"
    PROMISE_KEPT = "promise_kept"
    PROMISE_PARTIAL = "promise_partial"
    PROMISE_BROKEN = "promise_broken"
    QUEST_COMPLETED = "quest_completed"
    HELPED_NPC = "helped_npc"
    DEBT_REPAID = "debt_repaid"
    GOODS_RETURNED = "goods_returned"
    BETRAYAL = "betrayal"
    SECRET_REVEALED = "secret_revealed"
    DISHONESTY = "dishonesty"
    PERSONAL_DETAIL_CORRECTED = "personal_detail_corrected"
    SAFE_WITHDRAWAL = "safe_withdrawal"
    APOLOGY_ONLY = "apology_only"
    APOLOGY_WITH_REPAIR = "apology_with_repair"


class EvidenceKind(str, Enum):
    NONE = "none"
    PLAYER_REPORT = "player_report"
    DIRECT_MESSAGE = "direct_message"
    GAME_SYSTEM = "game_system"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MemoryProposal(StrictModel):
    memory_type: MemoryType
    memory_key: str
    summary: str
    evidence_quote: str
    proposed_status: ProposedStatus
    importance: float
    confidence: float

    @field_validator("memory_key", "summary", "evidence_quote")
    @classmethod
    def non_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("Text fields must not be empty")
        return value


class RelationshipProposal(StrictModel):
    event_type: RelationshipEventType
    evidence_kind: EvidenceKind
    evidence_quote: str


class NPCTurn(StrictModel):
    reply: str
    memories: list[MemoryProposal]
    relationship_event: RelationshipProposal

    @field_validator("reply")
    @classmethod
    def valid_reply(cls, value: str) -> str:
        if not value or len(value) > 1200:
            raise ValueError("NPC reply must contain 1 to 1200 characters")
        return value

    @field_validator("memories")
    @classmethod
    def limited_memories(cls, value: list[MemoryProposal]) -> list[MemoryProposal]:
        if len(value) > 3:
            raise ValueError("At most three memory proposals are allowed per turn")
        return value


class AgentOutputError(ValueError):
    """Raised when a model result cannot be safely parsed or grounded."""


def parse_agent_output(raw: str, player_message: str) -> NPCTurn:
    try:
        value = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise AgentOutputError("The AI returned an invalid structured response.") from exc
    if not isinstance(value, dict):
        raise AgentOutputError("The AI returned an invalid structured response.")
    reply = value.get("reply")
    if not isinstance(reply, str) or not reply.strip() or len(reply.strip()) > 1200:
        raise AgentOutputError("The AI returned no usable dialogue reply.")

    # Memory and relationship metadata is best-effort. A bad proposal must never
    # discard otherwise valid dialogue or turn ordinary conversation into an error.
    memories: list[MemoryProposal] = []
    raw_memories = value.get("memories", [])
    rejected_memories = 0
    if isinstance(raw_memories, list):
        for item in raw_memories[:3]:
            try:
                proposal = MemoryProposal.model_validate(item)
            except ValidationError:
                rejected_memories += 1
                continue
            if not _memory_is_grounded(proposal, player_message):
                rejected_memories += 1
                continue
            memories.append(proposal)
    else:
        rejected_memories = 1
    if rejected_memories:
        logger.info("Skipped %d invalid or ungrounded memory proposal(s); dialogue retained", rejected_memories)

    try:
        relationship = RelationshipProposal.model_validate(value.get("relationship_event"))
    except ValidationError:
        relationship = _no_relationship_event()
        logger.info("Skipped invalid relationship proposal; dialogue retained")
    if not _relationship_is_grounded(relationship, player_message):
        relationship = _no_relationship_event()
        logger.info("Skipped ungrounded relationship proposal; dialogue retained")

    try:
        return NPCTurn(reply=reply.strip(), memories=memories, relationship_event=relationship)
    except ValidationError as exc:
        raise AgentOutputError("The AI returned an invalid structured response.") from exc


def _memory_is_grounded(proposal: MemoryProposal, player_message: str) -> bool:
    if len(proposal.summary) > 280 or len(proposal.memory_key) > 80 or len(proposal.evidence_quote) > 500:
        return False
    if proposal.evidence_quote.casefold() not in player_message.casefold():
        return False
    if not 0 <= proposal.importance <= 1 or not 0 <= proposal.confidence <= 1:
        return False
    evidence_words = {word for word in re.findall(r"[\w'-]+", proposal.evidence_quote.casefold()) if len(word) > 2}
    key_words = {word for word in re.findall(r"[\w'-]+", proposal.memory_key.casefold()) if len(word) > 2}
    return bool(key_words) and key_words.issubset(evidence_words)


def _no_relationship_event() -> RelationshipProposal:
    return RelationshipProposal(event_type=RelationshipEventType.NONE, evidence_kind=EvidenceKind.NONE, evidence_quote="")


def _relationship_is_grounded(relationship: RelationshipProposal, player_message: str) -> bool:
    if relationship.event_type is RelationshipEventType.NONE:
        return relationship.evidence_kind is EvidenceKind.NONE and not relationship.evidence_quote
    return bool(
        relationship.evidence_quote
        and len(relationship.evidence_quote) <= 500
        and relationship.evidence_quote.casefold() in player_message.casefold()
    )
