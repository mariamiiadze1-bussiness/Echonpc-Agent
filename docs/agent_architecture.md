# EchoNPC AI agent architecture

## Runtime flow

1. Streamlit receives a message only after the current Supabase Auth session is verified with auth.get_user.
2. The server derives the player UUID from that verified Auth user. It never accepts a player ID, email or alias from a URL or model response.
3. The server creates or resumes a conversation for the selected NPC, then stores the player message with a UUID idempotency key.
4. services.memory.retrieve_memories selects at most ten records for that player/NPC pair using a simple score: word overlap (45%), importance (30%), recency (15%), plus small bonuses for identity and outstanding/disputed items.
5. Up to eight recent messages, the selected local JSON character profile, the current relationship and retrieved source records form the bounded Groq prompt. The held-out evaluation dataset is never loaded by production code.
6. Groq returns one strict JSON object containing the NPC reply, up to three proposed memories and one proposed relationship event.
7. Pydantic validates the schema. Python rejects proposals whose exact evidence quote is absent from the current player message, whose memory key is unsupported by that quote, or whose values exceed bounds. The server stores the source quote as the canonical summary; an AI paraphrase cannot replace it.
8. The server labels all player-supplied facts as reported. Fulfillment/broken/quest status is stored as a player claim only and must be corroborated by a game engine before it can affect trust.
9. The server calls the service-role-only save_agent_turn Postgres function. It writes the assistant reply, memories and any approved relationship event in one transaction. Unique turn IDs and memory hashes prevent replay from duplicating a completed turn.
10. Streamlit reloads the conversation, memory panel and relationship score from Supabase after commit. A failed call is shown as failed; no canned AI response is used.

## Components

- agent/schemas.py: strict Pydantic output models and evidence validation.
- agent/prompts.py: NPC profile prompt and serialized, untrusted context.
- agent/groq_client.py: official Groq Python SDK, configurable model and safe provider errors.
- agent/memory_extractor.py: source-quote validation, conservative status claims and stable content hashes.
- agent/orchestrator.py: message validation and turn workflow.
- services/authentication.py: Supabase email/password Auth, session refresh and verified identity.
- services/database.py: server-only Supabase client and methods bound to one verified player UUID.
- services/memory.py: explainable lexical/recency/importance retrieval.
- services/relationships.py: local 0–100 rule bands and deterministic validation.
- database/schema.sql: data model, RLS, restricted grants, idempotent atomic writes and reset function.

## Relationship behavior limit

The app has no game engine that can witness quest completion, repayment, betrayal or a kept promise. Those messages are stored as reported claims and do not change trust. At this stage the model can only propose a relationship event; Python independently validates a direct request to access another player's private records, and the database applies the existing -3 unauthorized-access rule once per turn. A future game-state integration can submit separately authenticated, witnessed events to the same deterministic rules. The score is a fictional mechanic, not a validated psychological measure.

## Failure behavior

The current turn uses an idempotent UUID. The user message is saved before the Groq call so a timeout can be retried. If the response was generated but the database write failed, the server session keeps the validated result for retry. The final persistence function commits the response, memories and relationship event together. The browser never sees a success indicator until storage is confirmed.

No credentials are bundled in the repository. See docs/groq_setup.md, docs/supabase_setup.md, docs/security.md and docs/agent_testing.md.
