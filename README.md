# EchoNPC — Guest Play and Portable NPCs

**Every choice leaves an echo.** EchoNPC is a medieval fantasy RPG prototype with three AI NPCs, a world map, relationship state, and player-scoped memory. Visitors can try the experience in temporary Guest Mode. Developers can authenticate with Supabase, customize the original NPC templates, test a temporary dialogue, and download JSON, text prompt, or a portable Python ZIP package.

## Run locally

Python 3.11 or newer is recommended.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .streamlit\secrets.example.toml .streamlit\secrets.toml
streamlit run app.py
```

Guest Mode needs a working Groq key for live NPC replies. It does not connect to Supabase, so the world map and temporary guest state remain available when Supabase is down. Without Groq, the app may render but cannot provide AI dialogue. Optional NPC speech uses ElevenLabs; add its API key and three distinct voice IDs to the ignored local `.streamlit/secrets.toml`, then enable voices in Settings. Voice playback is limited to 20 synthesis attempts per session and cached only in session memory. Never add real credentials to GitHub.

## Guest Mode

Choose **Enter as Guest**, optionally enter an alias, then use the existing world map. NPC conversations, memories, promises, decisions, relationships, location, and usage counters remain isolated in Streamlit session state through normal reruns and in-app navigation. Starting a conversation with an NPC preserves that guest's longer-term NPC memories, and changing NPC preserves the other NPC's records. The guest limit is 20 player turns per session and four messages per minute.

Guest records are not written to Supabase or a local database. They are held in the Streamlit server session and can disappear when the tab closes, the browser reloads, the server restarts, or the session expires. Guest messages and selected context are sent to Groq to generate replies. Use fictional information. **Settings → Reset Guest Memory** erases the current guest session after confirmation.

## Developer Access and authentication

Developer Access opens the account screen. Registration uses Supabase Auth `sign_up`; login uses `sign_in_with_password`. After email confirmation is disabled in Supabase, signup should return a session and route to the world map. A guest session is not copied to an account during login. Export access requires a verified Supabase Auth session; a hidden download control alone is not the access check.

Configure Auth and database permissions by following [Supabase setup](docs/supabase_setup.md). Add the same top-level values to local `.streamlit/secrets.toml` and Streamlit Community Cloud secrets:

```toml
SUPABASE_URL = "https://your-project-ref.supabase.co"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
SUPABASE_SECRET_KEY = "sb_secret_..."
GROQ_API_KEY = "your Groq key"
GROQ_MODEL = "openai/gpt-oss-20b"
# Optional TTS; assign three distinct, API-accessible voice IDs.
ELEVENLABS_API_KEY = "your ElevenLabs key"
ALDRIC_VOICE_ID = "Aldric voice ID"
VALEN_VOICE_ID = "Sir Valen voice ID"
LYRA_VOICE_ID = "Lyra voice ID"
```

The publishable (or legacy anon) key is for Auth. The Supabase secret/service-role key is server-side only and never belongs in browser code or a public repository. `research/` includes source and derived research material and is excluded from Git; verify it remains absent from staging. Review [security and privacy](docs/security.md) before sharing the app.

## Export Studio

Open **Export NPC** from an NPC interaction or the navigation. Guests are asked to use Developer Access; the selected NPC is retained through authentication, while guest messages and memories are not migrated. A verified developer can edit the template's identity, personality, backstory, style, game setting, boundaries, memory capabilities, initial trust, and bounded relationship rules. **Reset to Original** resets that NPC's draft. Preview and temporary dialogue are isolated to the Streamlit session and do not modify the public demonstration character or Supabase memory.

Downloads are generated on the server only after authorization:

- JSON character configuration, with schema version and capability/rule settings.
- Reusable text system prompt containing character information only.
- ZIP with config, schema, relationship rules, 30 synthetic dialogue style references, portable runtime, setup example, and a pending-license notice.

Exports contain no conversation data, player memories, keys, tokens, or held-out evaluation scenarios. Licensing terms are pending; this package does not grant commercial use or redistribution rights.

## Portable runtime

The ZIP provides a Groq-backed Python runtime that is separate from Streamlit and Supabase. It includes in-memory and SQLite stores scoped by both player ID and NPC ID, bounded inputs, structured memory validation, relationship updates, and a command-line example. Install its `requirements.txt`, configure `GROQ_API_KEY` privately using `.env.example` as a checklist, then run `python example.py`. The example makes live Groq calls and checks recall across a reopened SQLite database; live service behavior has not been verified here. The offline tests use an injected fake provider to verify memory persistence and isolation.

Call the engine from a trusted game backend:

```python
result = engine.respond(
    player_id=authenticated_game_player_id,
    npc_id="merchant_01",
    player_message="I will return the silver key tomorrow.",
    game_context={"verified_events": []},
)
# result: response, memory_events, relationship, trust_score_change
```

The caller must derive the player ID from its authenticated game session. Only a trusted backend may supply verified game events; do not expose the runtime directly to an untrusted client. This is an engine-agnostic Python component, not a Unity/Unreal plugin or HTTP service. To integrate Unity or Unreal, host it behind a separately authenticated game backend/API. A REST API and engine-specific SDKs are future work. See [portable runtime notes](docs/portable_runtime.md).

## Architecture and evaluation

- `agent/`: shared Groq turn preparation, structured responses, memory and relationship validation.
- `services/interfaces.py`: shared store contract; `GuestMemoryStore` uses the current Streamlit session, and `SupabaseMemoryStore` binds persistent operations to a verified Auth UUID.
- `portable_runtime/`: standalone Python runtime and SQLite/in-memory storage.
- `views/export_studio.py` and `services/exporting.py`: session-local customization and access-checked downloads.
- `database/schema.sql`: Supabase schema, RLS and server-only write functions for authenticated player data.
- `tests/`: offline tests. `research/` is not used by app/runtime.

Player messages and selected memories are sent to Groq for response generation. Authenticated player state persists in Supabase and can be erased from Settings. Guests have temporary server-side session state. The survey site and its responses are separate and are not imported or included in any export. The project has not been evaluated with survey participants for Guest Mode or NPC exports.

## Checks

```powershell
python scripts/validate_dataset.py
python -m pytest -q tests
python -m compileall -q app.py agent services views components portable_runtime tests
```

These offline checks do not verify live Groq, Supabase Auth, hosted secrets, or Streamlit deployment. Read [deployment instructions](STREAMLIT_DEPLOYMENT.md) before pushing.

## Limitations and next steps

- Session-state guest data can reset as described above; it is not recoverable across sessions.
- Groq availability/model configuration is required for actual dialogue. The provider call can fail; no scripted dialogue fallback is used.
- Relationship trust changes require backend-verified game events, except the app's existing deterministic direct-access event rule. The prototype has no game engine to verify quests or promises.
- The ZIP runs as a Python component. It is not a hosted service or turnkey Unity/Unreal integration.
- Live auth, live Groq, deployment, and user acceptance testing remain manual tasks.
- The research evaluation should be completed and reviewed before making study or production claims.
