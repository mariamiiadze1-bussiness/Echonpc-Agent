# Portable NPC runtime

The Export Studio ZIP is an engine-agnostic Python backend component. It includes `character.json` with the selected NPC's conversation profile and shared world canon, a reusable character prompt, a JSON memory schema, relationship configuration, 30 synthetic style references for that NPC, `npc_agent.py`, `memory_store.py`, a CLI demo, requirements, a private environment checklist, and a licensing-status notice. Structured dialogue falls back to a plain text request if its output is unusable; that fallback cannot write memories or change trust. It does not bundle Streamlit, Supabase, EchoNPC player records, held-out scenarios, keys, or tokens.

## Try the downloaded package

Use Python 3.10 or newer, install the packaged `requirements.txt`, set `GROQ_API_KEY` and optionally `GROQ_MODEL` / `MEMORY_DB_PATH` in the private shell environment, then run `python example.py`. The example makes live Groq requests. It introduces a player, records a promise, closes and reopens the SQLite database, then asks the NPC to recall the promised item and time. It exits with an error if the expected memory was not saved or recalled.

The offline automated tests inject a fake Groq provider to test structured extraction, SQLite persistence across closing/reopening the database, and player isolation. They do not substitute fake answers in the shipped runtime. Live Groq/model availability has not been tested in this environment.

## API shape and integration boundary

The primary call is:

```python
result = engine.respond(
    player_id="server-derived-player-id",
    npc_id="merchant_01",
    player_message="I promise to return the silver key tomorrow.",
    game_context={"verified_events": []},
)
```

The result has `response`, `memory_events`, `relationship`, `relationship_events`, `trust_score_change`, and replay status. Both bundled stores partition messages, memories, and relationships by player ID and NPC ID. Use a stable player identifier derived from an authenticated game session; do not accept it from a client-supplied arbitrary request field.

This package is not an HTTP server, Unity package, or Unreal plugin. For those engines, put the Python runtime behind a separately deployed API that authenticates game users and derives their IDs on the server. That backend can pass only independently validated game events in `game_context.verified_events`. A game client must not be allowed to assert that it has verified its own quest or promise. This prototype does not include API authentication, HTTP transport, or a game-engine adapter.

The default storage is in-memory. Use `SQLiteMemoryStore` for a local demonstration; SQLite is not a multi-server database or a production deployment recommendation. No commercial or redistribution license is granted; licensing terms are pending.
