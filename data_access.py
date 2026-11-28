"""Small local data access helpers for the static Phase 1 JSON files."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent


def load_characters() -> dict[str, dict[str, Any]]:
    """Load the authored character profiles; these are not player memory records."""
    path = ROOT / "data" / "characters.json"
    try:
        profiles = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not load the local character profiles: {exc}") from exc
    result = {profile["npc_id"]: profile for profile in profiles}
    if len(result) != 3:
        raise RuntimeError("Expected three NPC profiles in data/characters.json")
    return result


def load_reference_scenarios() -> list[dict[str, Any]]:
    """Load development examples for the explicitly fictional journal preview only."""
    path = ROOT / "data" / "dialogues_reference.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_world_lore() -> dict[str, Any]:
    """Load author-maintained, shared fictional canon, separate from player memory."""
    path = ROOT / "data" / "world_lore.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_dialogue_flexibility_examples() -> list[dict[str, Any]]:
    """Load synthetic style references, never the held-out evaluation set."""
    path = ROOT / "data" / "dialogues_flexibility.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    examples = payload.get("examples", [])
    return examples if isinstance(examples, list) else []


def load_dialogue_personas() -> dict[str, dict[str, Any]]:
    """Load deeper authored conversation guidance for each NPC."""
    path = ROOT / "data" / "dialogue_personas.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}
