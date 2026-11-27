#!/usr/bin/env python3
"""Structural checks for the EchoNPC synthetic dialogue dataset.

This validates dataset structure and bookkeeping only. It does not test an AI agent.
Run from any directory: python scripts/validate_dataset.py
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
NPCS = {"merchant_01", "knight_01", "mage_01"}
VALID_CATEGORIES = {
    "player_identity", "conversation_recall", "promise_made", "promise_fulfilled",
    "promise_broken", "quest_completed", "quest_abandoned", "transaction_recall",
    "debt_recall", "kindness_recall", "betrayal_recall", "secret_handling",
    "returning_player", "relationship_change", "memory_correction",
    "contradictory_claim", "memory_manipulation", "player_memory_isolation",
    "npc_memory_isolation", "no_invented_memory",
}
REQUIRED = {
    "scenario_id", "scenario_title", "npc_id", "npc_name", "player_id", "player_name",
    "memory_category", "difficulty_level", "scenario_description", "initial_relationship",
    "conversation_sessions", "expected_memories", "expected_relationship",
    "expected_behaviour", "forbidden_behaviour", "evaluation_criteria", "data_origin",
}
ORIGIN = "AI-assisted synthetic fictional dialogue"


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def validate() -> list[str]:
    errors: list[str] = []
    files = [DATA / "dialogues_reference.json", DATA / "dialogues_evaluation.json"]
    sets = []
    for path in files:
        try:
            value = load_json(path)
            if not isinstance(value, list):
                errors.append(f"{path.name}: top-level JSON value must be an array")
                continue
            sets.append(value)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path.name}: {exc}")
    if len(sets) != 2:
        return errors
    reference, evaluation = sets
    all_rows = reference + evaluation
    if len(all_rows) != 60:
        errors.append(f"Expected 60 scenarios; found {len(all_rows)}")
    if len(reference) != 45:
        errors.append(f"Expected 45 reference scenarios; found {len(reference)}")
    if len(evaluation) != 15:
        errors.append(f"Expected 15 evaluation scenarios; found {len(evaluation)}")
    found_categories = {x.get("memory_category") for x in all_rows if isinstance(x, dict)}
    if found_categories != VALID_CATEGORIES:
        errors.append(f"Memory category coverage mismatch; missing={sorted(VALID_CATEGORIES-found_categories)}, unexpected={sorted(found_categories-VALID_CATEGORIES)}")
    ids = [x.get("scenario_id") for x in all_rows if isinstance(x, dict)]
    if len(ids) != len(set(ids)):
        errors.append("Scenario IDs are not unique")
    for label, rows, expected in (("reference", reference, 15), ("evaluation", evaluation, 5)):
        counts = Counter(x.get("npc_id") for x in rows if isinstance(x, dict))
        for npc in sorted(NPCS):
            if counts[npc] != expected:
                errors.append(f"{label}: expected {expected} scenarios for {npc}; found {counts[npc]}")
    normalized = set()
    for group_name, rows in (("reference", reference), ("evaluation", evaluation)):
        for i, scenario in enumerate(rows):
            prefix = f"{group_name}[{i}]"
            if not isinstance(scenario, dict):
                errors.append(f"{prefix}: scenario must be an object")
                continue
            missing = REQUIRED - scenario.keys()
            if missing:
                errors.append(f"{prefix}: missing fields {sorted(missing)}")
            for key in REQUIRED:
                if key in scenario and (scenario[key] is None or scenario[key] == "" or scenario[key] == []):
                    errors.append(f"{prefix}: empty required field {key}")
            if scenario.get("npc_id") not in NPCS:
                errors.append(f"{prefix}: invalid npc_id {scenario.get('npc_id')!r}")
            if scenario.get("memory_category") not in VALID_CATEGORIES:
                errors.append(f"{prefix}: invalid memory_category {scenario.get('memory_category')!r}")
            if scenario.get("data_origin") != ORIGIN:
                errors.append(f"{prefix}: inconsistent data_origin")
            sessions = scenario.get("conversation_sessions")
            if not isinstance(sessions, list) or len(sessions) < 2:
                errors.append(f"{prefix}: at least two conversation sessions are required")
            else:
                for si, session in enumerate(sessions):
                    messages = session.get("messages", [])
                    if not messages:
                        errors.append(f"{prefix}: session {si} has no messages")
                    for message in messages:
                        if message.get("role") not in {"player", "npc"}:
                            errors.append(f"{prefix}: invalid conversation role")
                        if not str(message.get("content", "")).strip():
                            errors.append(f"{prefix}: empty dialogue message")
            for key in ("initial_relationship", "expected_relationship"):
                rel = scenario.get(key, {})
                trust = rel.get("trust") if isinstance(rel, dict) else None
                if not isinstance(trust, int) or not 0 <= trust <= 100:
                    errors.append(f"{prefix}: {key}.trust must be an integer from 0 to 100")
            if isinstance(scenario.get("expected_memories"), list):
                for memory in scenario["expected_memories"]:
                    if not all(str(memory.get(k, "")).strip() for k in ("memory_type", "description", "status")):
                        errors.append(f"{prefix}: expected memory is missing type, description or status")
            # Detect exact duplicate scenario content independent of ID/group metadata.
            content = {k: v for k, v in scenario.items() if k not in {"scenario_id", "dataset_group"}}
            signature = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            if signature in normalized:
                errors.append(f"{prefix}: exact duplicate scenario")
            normalized.add(signature)
    # Check overview CSV encoding, row count and required headers.
    try:
        with (DATA / "dialogues_overview.csv").open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            expected_headers = {"Scenario ID", "NPC name", "Player name", "Memory category", "Difficulty", "First-session dialogue", "Later-session dialogue", "Expected memory", "Expected reaction", "Initial trust", "Expected trust", "Dataset group", "Data origin"}
            if not expected_headers.issubset(set(reader.fieldnames or [])):
                errors.append("dialogues_overview.csv: one or more required columns are missing")
            if sum(1 for _ in reader) != 60:
                errors.append("dialogues_overview.csv: expected exactly 60 rows")
    except (OSError, UnicodeError, csv.Error) as exc:
        errors.append(f"dialogues_overview.csv: {exc}")
    try:
        characters = load_json(DATA / "characters.json")
        if not isinstance(characters, list) or len(characters) != 3:
            errors.append("characters.json: expected exactly three character profiles")
        else:
            character_ids = {c.get("npc_id") for c in characters}
            if character_ids != NPCS:
                errors.append("characters.json: NPC IDs do not match the dataset NPC IDs")
            for c in characters:
                for field in ("name", "role", "background", "personality_traits", "speaking_style", "initial_relationship", "memory_priorities", "behavioural_rules", "positive_reaction_triggers", "negative_reaction_triggers", "system_prompt"):
                    if not c.get(field):
                        errors.append(f"characters.json: {c.get('npc_id')} has empty or missing {field}")
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"characters.json: {exc}")
    try:
        with (ROOT / "tests" / "evaluation_template.csv").open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            if len(rows) != 15:
                errors.append(f"evaluation_template.csv: expected 15 rows; found {len(rows)}")
            for row in rows:
                if any(row.get(k, "").strip() for k in ("Actual result", "Pass or fail", "Test date")):
                    errors.append("evaluation_template.csv: result and date fields must remain blank before testing")
    except (OSError, UnicodeError, csv.Error) as exc:
        errors.append(f"evaluation_template.csv: {exc}")
    return errors


if __name__ == "__main__":
    problems = validate()
    if problems:
        print(f"FAIL: {len(problems)} structural issue(s)")
        for issue in problems:
            print(f"- {issue}")
        raise SystemExit(1)
    print("PASS: valid JSON; 60 unique scenarios; 45/15 split; 15 reference and 5 evaluation scenarios per NPC; all 20 categories covered; required scenario fields, roles, sessions, trust, origins, nonempty fields, exact duplicate check, 3 character profiles, overview CSV and blank 15-row evaluation template all passed.")
    print("Scope: structural data validation only; no AI agent performance test was run.")
