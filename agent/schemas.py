from __future__ import annotations

from enum import Enum
import re

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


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
        result = NPCTurn.model_validate_json(raw)
    except ValidationError as exc:
        raise AgentOutputError("The AI returned an invalid structured response.") from exc

    if len(result.memories) > 3:
        raise AgentOutputError("The AI proposed too many memories.")
    for proposal in result.memories:
        if len(proposal.summary) > 280 or len(proposal.memory_key) > 80:
            raise AgentOutputError("A proposed memory exceeded its length limit.")
        if len(proposal.evidence_quote) > 500:
            raise AgentOutputError("A memory evidence quote exceeded its limit.")
        if proposal.evidence_quote.casefold() not in player_message.casefold():
            raise AgentOutputError("A proposed memory was not grounded in the current player message.")
        if not 0 <= proposal.importance <= 1 or not 0 <= proposal.confidence <= 1:
            raise AgentOutputError("A proposed memory score was outside the allowed range.")
        evidence_words = {word for word in re.findall(r"[\w'-]+", proposal.evidence_quote.casefold()) if len(word) > 2}
        key_words = {word for word in re.findall(r"[\w'-]+", proposal.memory_key.casefold()) if len(word) > 2}
        if not key_words or not key_words.issubset(evidence_words):
            raise AgentOutputError("A proposed memory key was not supported by its evidence quote.")

    relationship = result.relationship_event
    if relationship.event_type is RelationshipEventType.NONE:
        if relationship.evidence_kind is not EvidenceKind.NONE or relationship.evidence_quote:
            raise AgentOutputError("An empty relationship event contained evidence.")
    else:
        if not relationship.evidence_quote or len(relationship.evidence_quote) > 500:
            raise AgentOutputError("A relationship event is missing bounded evidence.")
        if relationship.evidence_quote.casefold() not in player_message.casefold():
            raise AgentOutputError("A relationship proposal was not grounded in the current player message.")

    return result
