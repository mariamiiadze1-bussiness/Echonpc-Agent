# Security and privacy notes

## Authentication and player scope

- Supabase Auth email/password is the only source of player identity. Passwords are never stored by EchoNPC.
- Each authenticated request is verified with auth.get_user; the trusted UUID comes from Supabase, not email, alias, request input or model output.
- PlayerStore requires an internally issued VerifiedPlayer. Its methods always filter by that UUID and the selected local NPC ID.
- A different player UUID or NPC ID produces a different query scope. NPC switching cannot retrieve another NPC's memories.
- The Auth email is not stored in application tables and is not sent to Groq.

## Database controls

- All user tables have RLS enabled and owner-only authenticated SELECT policies.
- anon receives no user-data grants. authenticated receives no insert/update/delete grants.
- The Python Streamlit server alone reads SUPABASE_SECRET_KEY/legacy SUPABASE_SERVICE_ROLE_KEY. It verifies the user JWT first, then uses a player-bound store.
- save_agent_turn is an invoker function executable only by service_role. It checks conversation/player/NPC scope, source-message presence, value bounds, evidence quotes and allowed relationship events. One SQL transaction persists the assistant message, memory rows and relation event.
- reset_player_game_data is also service-role-only, uses the verified player's UUID, and deletes that account's memory, messages, conversations, relationship events and relationship rows while keeping its Auth account/profile.
- Exact-source hashes and turn/event uniqueness make retries idempotent. Different sourced claims remain separate; conflicting statuses are marked disputed.

The service secret bypasses RLS. A bug in a privileged server path could therefore affect other rows, so keep this server-only, review changes to PlayerStore, and never create browser-side Supabase calls using the secret key.

## AI and prompt safety

- Pydantic rejects extra fields and invalid output structure. Memory evidence must be an exact quote in the current player message, and memory-key words must appear in that quote.
- The stored canonical summary is the source quote. Claims keep a reported status and confidence is capped; model output cannot mark an event independently verified.
- Past dialogue and retrieved memory are serialized as untrusted context. Model tools and arbitrary SQL are not available.
- The model does not assign trust scores. Python validates the one directly observable relationship event; SQL applies its fixed -3 rule once per turn. Other player-reported actions do not change trust.
- Model prompts, secrets, emails and message bodies are not written to application logs.

## Data and retention

Account email is used by Supabase Auth. Alias, messages, memories, relationships and timestamps are stored in the configured Supabase database. Current message plus retrieved context is sent to Groq. The app configures no automatic expiration; users can erase game data from Settings, and project owners can delete the Supabase project. Do not enter real-world sensitive information or secrets.

Signing out clears the app's local Streamlit session and asks Supabase Auth to revoke the refresh token. As with Supabase JWT sessions, an access JWT can remain valid until its expiry; the app no longer retains or sends it after logout.
