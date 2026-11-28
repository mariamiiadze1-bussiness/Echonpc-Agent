"""CLI demonstration: introduce, promise, close/reopen SQLite, then recall."""
from __future__ import annotations

import os
from pathlib import Path

try:  # Package import in tests; local imports when this directory is run as a package-free ZIP.
    from .memory_store import SQLiteMemoryStore
    from .npc_agent import NPCMemoryEngine, load_character
except ImportError:  # pragma: no cover - exercised by direct `python example.py` execution.
    from memory_store import SQLiteMemoryStore
    from npc_agent import NPCMemoryEngine, load_character


def main() -> None:
    config_path = Path(__file__).with_name("character.json")
    database_path = Path(os.environ.get("MEMORY_DB_PATH", "./example_npc_memory.sqlite3"))
    player_id = "portable-example-player"
    character = load_character(config_path)

    store = SQLiteMemoryStore(database_path)
    store.reset_player(player_id)
    engine = NPCMemoryEngine(character, store=store)
    print("1. Player introduces themselves")
    first = engine.respond(player_id, engine.npc_id, "I am Rowan, a cartographer who maps the northern roads.")
    print(f"NPC: {first['response']}\n")

    print("2. Player makes a promise")
    second = engine.respond(player_id, engine.npc_id, "I promise to return the silver key tomorrow.")
    print(f"NPC: {second['response']}\n")
    store.close()

    print("3. Open a new store against the saved SQLite file")
    reopened = SQLiteMemoryStore(database_path)
    engine_after_reload = NPCMemoryEngine(character, store=reopened)
    print("4. Ask the NPC to recall the promise")
    recalled = engine_after_reload.respond(player_id, engine_after_reload.npc_id,
                                           "What did I promise to return, and when?")
    print(f"NPC: {recalled['response']}\n")
    memory_records = reopened.get_memories(player_id, engine_after_reload.npc_id)
    if not any("silver key" in item["evidence_quote"].casefold() for item in memory_records):
        reopened.close()
        raise SystemExit("The model did not save the promise memory. Inspect Groq output and retry.")
    if "silver key" not in recalled["response"].casefold() or "tomorrow" not in recalled["response"].casefold():
        reopened.close()
        raise SystemExit("Memory was saved, but the NPC did not accurately recall both the item and time.")
    print("PASS: the promise was saved, reloaded, and recalled with both the item and time.")
    reopened.close()


if __name__ == "__main__":
    main()
