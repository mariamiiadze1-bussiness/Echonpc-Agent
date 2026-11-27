from __future__ import annotations

import hashlib
import re
from typing import Any

from agent.schemas import MemoryType, NPCTurn, ProposedStatus

STATUS_BY_PROPOSAL = {
    ProposedStatus.UNKNOWN: "reported",
    ProposedStatus.OPEN: "reported_open",
    ProposedStatus.IN_PROGRESS: "reported_in_progress",
    ProposedStatus.FULFILLED: "reported_fulfilled",
    ProposedStatus.BROKEN: "reported_broken",
    ProposedStatus.PARTIAL: "reported_partial",
    ProposedStatus.COMPLETED: "reported_completed",
    ProposedStatus.ABANDONED: "reported_abandoned",
    ProposedStatus.WITHDRAWN: "reported_withdrawn",
}


def _status_is_supported(status: ProposedStatus, quote: str) -> bool:
    patterns = {
        ProposedStatus.OPEN: r"\b(promise|promised|will|shall|intend|plan|going to|owe)\b",
        ProposedStatus.IN_PROGRESS: r"\b(started|working on|in progress|currently)\b",
        ProposedStatus.FULFILLED: r"\b(fulfilled|returned|repaid|completed|finished|delivered|kept my promise|already did)\b",
        ProposedStatus.COMPLETED: r"\b(completed|finished|delivered|already did|done)\b",
        ProposedStatus.BROKEN: r"\b(broke|failed|forgot|did not|didn't|never)\b",
        ProposedStatus.PARTIAL: r"\b(partial|partly|only \w+|some but|not all)\b",
        ProposedStatus.ABANDONED: r"\b(abandoned|gave up|quit|stopped)\b",
        ProposedStatus.WITHDRAWN: r"\b(withdraw|take back|cancel)\b",
    }
    pattern = patterns.get(status)
    return status is ProposedStatus.UNKNOWN or bool(pattern and re.search(pattern, quote, re.I))


def _normalized_quote(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold()).strip()


def approved_memory_payloads(output: NPCTurn, player_message: str) -> list[dict[str, Any]]:
    """Keep source claims attributed and make exact-source duplicates idempotent."""
    result: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for proposal in output.memories:
        quote = proposal.evidence_quote.strip()
        if not quote or len(quote) > 500 or quote.casefold() not in player_message.casefold():
            continue
        normalized = _normalized_quote(quote)
        identity = (proposal.memory_type.value, normalized)
        if identity in seen:
            continue
        seen.add(identity)
        key_words = re.findall(r"[\w'-]+", proposal.memory_key.casefold())
        evidence_words = {w for w in re.findall(r"[\w'-]+", quote.casefold()) if len(w) > 2}
        if not key_words or any(w not in evidence_words for w in key_words if len(w) > 2):
            continue
        digest = hashlib.sha256(f"{proposal.memory_type.value}\0{normalized}".encode("utf-8")).hexdigest()
        # Confidence means confidence in the interpreted event, not in the fact
        # that the quote was said. Player-supplied claims stay capped and reported.
        model_confidence = max(0.0, min(0.65, proposal.confidence))
        importance = max(0.1, min(1.0, proposal.importance))
        status = STATUS_BY_PROPOSAL[proposal.proposed_status] if _status_is_supported(proposal.proposed_status, quote) else "reported"
        if proposal.memory_type in (MemoryType.PLAYER_IDENTITY, MemoryType.CONVERSATION, MemoryType.DECISION,
                                    MemoryType.TRANSACTION, MemoryType.DEBT, MemoryType.KINDNESS,
                                    MemoryType.LOYALTY, MemoryType.BETRAYAL, MemoryType.SECRET,
                                    MemoryType.DISCOVERY, MemoryType.RELATIONSHIP_HISTORY):
            status = "reported"
        result.append({
            "memory_type": proposal.memory_type.value,
            "memory_key": " ".join(key_words)[:80],
            "content_hash": digest,
            "content": {
                # Canonical summaries are source text, not an unchecked model paraphrase.
                "summary": quote[:280],
                "evidence_quote": quote,
                "source_kind": "player_report",
                "claimed_status": proposal.proposed_status.value,
            },
            "importance": importance,
            "confidence": model_confidence,
            "status": status,
        })
    return result
