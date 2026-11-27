# Frontend architecture and integration boundaries

## Current runtime

`app.py` owns Streamlit configuration, Auth session verification and route dispatch. `views/` contains page renderers. `components/` contains shared navigation, character cards, dialogue styling and the relationship indicator. `data_access.py` loads authored local JSON profiles. `styles/global.css` contains the visual system. Original raster assets are stored under `assets/`.

The app uses Supabase Auth, Supabase PostgreSQL and Groq from the Python server. A verified Supabase Auth UUID scopes persistent records. The user email is not stored in application tables or sent to Groq. Service credentials are read only from local Streamlit secrets or environment variables.

## Current routes

Home → Enter the Realm → Character Selection → NPC Interaction Room → Memory Journal → About EchoNPC. Navigation buttons update `st.session_state.page`. A selected NPC is stored as an NPC ID, never inferred from a player name.

## Service interfaces

`services/interfaces.py` defines explicit boundaries:

- `get_character_profile(npc_id)` reads the real local character profile.
- `get_player_memories(player_id, npc_id)` reads source-backed player memories.
- `generate_npc_response(player_id, npc_id, message)` calls the validated Groq orchestrator.
- `update_player_memory(player_id, npc_id, event)` persists through the atomic turn transaction.
- `get_relationship_status(player_id, npc_id)` reads the scoped game relationship.
- `reset_player_memory(player_id, npc_id)` resets this player's game data.

`services/authentication.py` verifies Auth sessions, and `services/database.py` binds reads/writes to that UUID. `agent/` creates bounded prompts, validates structured outputs and grounds memories in exact source quotes. Writes use service-role-only database functions; RLS remains enabled with owner-scoped reads. Never pass held-out evaluation scenarios as agent examples.

## Planned workflow illustration

Player input → verified identity and scoped retrieval → Groq response with strict schema → source/evidence validation → atomic assistant/message/memory commit. Live service behavior still needs an end-to-end test using separate development credentials. See `docs/agent_testing.md` and `docs/security.md`.
