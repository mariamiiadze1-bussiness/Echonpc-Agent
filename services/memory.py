from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Any


def _tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[\w']+", value.casefold()) if len(token) > 2}


def _recency(created_at: str | None) -> float:
    if not created_at:
        return 0.0
    try:
        stamp = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        days = max(0.0, (datetime.now(timezone.utc) - stamp.astimezone(timezone.utc)).total_seconds() / 86400)
        return math.exp(-days / 45)
    except (TypeError, ValueError):
        return 0.0


def retrieve_memories(records: list[dict[str, Any]], query: str, *, limit: int = 10) -> list[dict[str, Any]]:
    """Explainable lexical retrieval ranked by relevance, importance and recency."""
    query_words = _tokens(query)
    scored: list[tuple[float, dict[str, Any]]] = []
    for record in records:
        content = record.get("content") or {}
        searchable = " ".join((
            str(record.get("memory_type", "")), str(record.get("memory_key", "")),
            str(content.get("summary", "")), str(content.get("evidence_quote", "")),
        ))
        words = _tokens(searchable)
        overlap = len(query_words & words) / max(1, len(query_words))
        status = str(record.get("status", ""))
        ongoing_bonus = 0.15 if status in ("reported_open", "reported_in_progress", "reported_partial", "disputed") else 0.0
        identity_bonus = 0.5 if record.get("memory_type") == "player_identity" else 0.0
        importance = max(0.0, min(1.0, float(record.get("importance", 0.5) or 0.5)))
        score = overlap * 0.45 + importance * 0.30 + _recency(record.get("updated_at") or record.get("created_at")) * 0.15 + ongoing_bonus + identity_bonus
        scored.append((score, record))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [record for _, record in scored[:max(1, min(limit, 10))]]


def memory_display_label(memory_type: str) -> str:
    return memory_type.replace("_", " ").title()
