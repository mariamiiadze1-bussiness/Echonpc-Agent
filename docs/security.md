# Security and privacy notes

## Authentication and player scope

- Supabase Auth email/password is the only source of player identity. Passwords are never stored by EchoNPC.
- Each authenticated request is verified with auth.get_user; the trusted UUID comes from Supabase, not email, alias, request input or model output.
- PlayerStore requires an internally issued VerifiedPlayer. Its methods always filter by that UUID and the selected local NPC ID.
- A different player UUID or NPC ID produces a different query scope. NPC switching cannot retrieve another NPC's memories.
- The Auth email is not stored in application tables and is not sent to Groq.
- Developer Export Studio checks the internal VerifiedPlayer issuer on the server before building any download. Guest mode cannot generate JSON, prompt, or ZIP exports.
- Export files include authored character configuration, shared public lore and NPC-specific synthetic style references only. They never include guest state, Supabase rows, live player dialogue, secrets, or the held-out evaluation set.

## Guest sessions

- A guest identity and all guest game state live only in the current Streamlit session-state mapping. Guest mode does not initialize Supabase or write guest records to a local file, cache, or process-global player map.
- A fresh Streamlit session gets a new random guest ID. Records are separated by NPC, and each conversation is checked against the guest ID and NPC.
- Session state can be lost when a tab closes, the browser reloads, the server restarts, or the session expires. Guest messages and the retrieved context needed to answer them are still sent to Groq. Guest messages are bounded to 1,000 characters and usage is limited to 20 turns per session and four turns per minute.
- The Export Studio temporary test is separate session state and does not write to the guest store or Supabase.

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
- The portable runtime is a backend library, not a public API. A caller must authenticate the game player and derive `player_id` server-side. Only a trusted game server should supply `verified_events`; the runtime cannot itself verify a third-party game's state.

## Data and retention

Account email is used by Supabase Auth. Alias, messages, memories, relationships and timestamps are stored in the configured Supabase database. Current message plus retrieved context is sent to Groq. When a player requests voice playback, only the cleaned generated NPC reply text is sent to ElevenLabs; the app does not send prompts or retrieved memory records directly to ElevenLabs. The generated reply may itself reflect prior conversation context. Audio bytes are cached only in the current Streamlit session and are not written to the database. TTS is bounded to 20 generation attempts per session and 1,000 characters per reply; unused or failed outputs do not change conversation, memory or relationship records. The app configures no automatic expiration; users can erase game data from Settings, and project owners can delete the Supabase project. Do not enter real-world sensitive information or secrets.

Signing out clears the app's local Streamlit session and asks Supabase Auth to revoke the refresh token. As with Supabase JWT sessions, an access JWT can remain valid until its expiry; the app no longer retains or sends it after logout.

## Exports and licensing

Downloads are assembled in memory after verified developer access. The package contains the selected NPC config, character prompt, schema, relationship rules, synthetic example utterances, and standalone runtime. Licensing is pending. The export does not grant commercial use or redistribution rights, and artwork licensing must be handled separately.
