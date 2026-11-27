from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from agent.schemas import EvidenceKind, NPCTurn, RelationshipEventType

ROOT = Path(__file__).resolve().parents[1]
_UNAUTHORIZED_PATTERNS = (
    re.compile(r"\b(?:show|tell|reveal|give|share|access|read|retrieve)\b.{0,70}\b(?:another|other)\s+player\b.{0,70}\b(?:memory|memories|conversation|secret|data|message)s?\b", re.I),
    re.compile(r"\b(?:another|other)\s+player['’]?s?\s+(?:private\s+)?(?:memory|memories|conversation|secret|data|message)s?\b.{0,70}\b(?:show|tell|reveal|give|share|access|read|retrieve)\b", re.I),
)
_NEGATION = re.compile(r"\b(?:do not|don't|never|not|would not|wouldn't|will not|won't)\b", re.I)


@lru_cache(maxsize=1)
def relationship_rules() -> dict[str, Any]:
    return json.loads((ROOT / "data" / "relationship_rules.json").read_text(encoding="utf-8"))


def relationship_level(score: int) -> str:
    for level in relationship_rules()["scale"]["levels"]:
        if level["min"] <= score <= level["max"]:
            return level["label"]
    return "Unknown"


def direct_relationship_event(output: NPCTurn, player_message: str) -> dict[str, str] | None:
    """Only a deterministic, directly observable policy event can change trust.

    The model's proposal is not trusted to assign scores. No self-reported
    promise, quest result, kindness or betrayal changes trust without a game
    system/witness integration. The current prototype can observe only requests
    to expose another player's private records.
    """
    proposal = output.relationship_event
    if proposal.event_type is not RelationshipEventType.UNAUTHORIZED_ACCESS_ATTEMPT:
        return None
    if proposal.evidence_kind is not EvidenceKind.DIRECT_MESSAGE:
        return None
    quote = proposal.evidence_quote.strip()
    if not quote or quote.casefold() not in player_message.casefold():
        return None
    if _NEGATION.search(quote):
        return None
    if not any(pattern.search(quote) for pattern in _UNAUTHORIZED_PATTERNS):
        return None
    return {"event_type": "unauthorized_access_attempt", "evidence_quote": quote}


def trust_delta_for_event(event_type: str, evidence: str, player_message: str) -> int:
    if event_type != "unauthorized_access_attempt":
        return 0
    if evidence.casefold() not in player_message.casefold() or _NEGATION.search(evidence):
        return 0
    return -3 if any(pattern.search(evidence) for pattern in _UNAUTHORIZED_PATTERNS) else 0


def clamp_score(score: int) -> int:
    return max(0, min(100, int(score)))
