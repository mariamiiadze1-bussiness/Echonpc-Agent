# EchoNPC AI agent architecture

## Runtime flow

1. The app selects a store from the current mode. Authenticated mode verifies the Supabase Auth session with `auth.get_user` and binds persistent storage to the resulting verified UUID. Guest mode creates/reuses an isolated Streamlit-session store and does not connect to Supabase.
2. Authenticated player identity comes from the verified Auth user, never a URL, widget, or model response. A guest receives a random per-session ID.
3. The server creates or resumes a conversation for the selected NPC, then stores the player message with a UUID idempotency key.
4. services.memory.retrieve_memories selects at most ten records for that player/NPC pair using a simple score: word overlap (45%), importance (30%), recency (15%), plus small bonuses for identity and outstanding/disputed items.
5. Up to eight recent messages, the selected character persona, shared public world canon, up to two relevant synthetic style references, the current relationship and retrieved source records form the bounded Groq prompt. The held-out evaluation dataset is never loaded by production code.
6. Groq first returns a structured object containing dialogue, up to three optional memory proposals and one optional relationship proposal. Empty metadata is valid. Invalid individual proposals are discarded without discarding a usable reply.
7. If the combined structured request is rejected or contains no usable reply, the app makes one bounded dialogue-only fallback request. That fallback creates no memories or relationship event. Python still validates source quotes and the server stores the source quote as the canonical summary; an AI paraphrase cannot replace it.
8. The server labels all player-supplied facts as reported. Fulfillment/broken/quest status is stored as a player claim only and must be corroborated by a game engine before it can affect trust.
9. The store persists the turn. Authenticated mode calls the service-role-only `save_agent_turn` Postgres function, which writes the assistant reply, memories, and approved event in one transaction. Guest mode updates only the current session-state store. Unique turn IDs prevent replaying a completed turn.
10. Streamlit reloads the conversation, memory panel, and relationship score from the selected store after commit. If both model requests fail, the app shows a clearly marked character-themed retry message, retains the player's text, and applies no memory or trust update.

## Components

- agent/schemas.py: bounded output models, independent dialogue/metadata validation and evidence checks.
- agent/prompts.py: NPC profile prompt and serialized, untrusted context.
- agent/groq_client.py: official Groq Python SDK, configurable model, dialogue fallback and redacted provider diagnostics.
- agent/memory_extractor.py: source-quote validation, conservative status claims and stable content hashes.
- agent/orchestrator.py: message validation and turn workflow.
- services/authentication.py: Supabase email/password Auth, session refresh and verified identity.
- services/database.py: server-only Supabase client and methods bound to one verified player UUID.
- services/guest_memory.py and services/store_factory.py: ephemeral per-session guest store and mode selection.
- services/exporting.py and views/export_studio.py: verified developer-only customization and server-generated downloads.
- portable_runtime/: standalone Python/Groq NPC engine with SQLite and in-memory player-scoped stores.
- services/memory.py: explainable lexical/recency/importance retrieval.
- services/relationships.py: local 0–100 rule bands and deterministic validation.
- database/schema.sql: data model, RLS, restricted grants, idempotent atomic writes and reset function.

## Relationship behavior limit

The app has no game engine that can witness quest completion, repayment, betrayal or a kept promise. Those messages are stored as reported claims and do not change trust. At this stage the model can only propose a relationship event; Python independently validates a direct request to access another player's private records, and the database applies the existing -3 unauthorized-access rule once per turn. A future game-state integration can submit separately authenticated, witnessed events to the same deterministic rules. The score is a fictional mechanic, not a validated psychological measure.

## Failure behavior

The current turn uses an idempotent UUID. The user message is saved before the Groq call so a timeout can be retried. If the response was generated but the database write failed, the server session keeps the validated result for retry. Provider diagnostics log bounded error class, HTTP status, code and redacted message only; they never log prompts, player messages, API keys or tokens. The final persistence function commits the response, accepted memories and approved relationship event together. The browser never sees a success indicator until storage is confirmed.

No credentials are bundled in the repository. See docs/groq_setup.md, docs/supabase_setup.md, docs/security.md and docs/agent_testing.md.
