# EchoNPC memory system specification

## Scope and ownership

Memory is fictional per-player state, not a universal NPC transcript. Every record is scoped to exactly one `(player_id, npc_id)` pair. The future application must authenticate the player, authorize the NPC context, and filter records before prompt construction. Never use a name alone as identity.

## Memory types

| Type | Store / create | Update and contradiction handling | Dialogue effect / uncertainty |
|---|---|---|---|
| Player identity | Stable player key and optional player-provided display name; create at explicit introduction. | Correct the display name with source and time; never merge IDs by matching names. | Address by known name; if identity mapping is ambiguous, ask. |
| Conversation | Short topic and salient statements with source session/message; create when useful to future interaction. | Add a later turn as a new event; retain source and time rather than overwriting incompatible statements. | Refer to prior topic only when retrieved; do not claim full transcript recall. |
| Event | What happened, participants, time/context, evidence and confidence; create from observation or attributed report. | Append corroboration/correction; preserve history and provenance. | Treat witnessed/corroborated events as stronger than unverified reports. |
| Promise | Speaker, commitment, beneficiary, due condition and status; create only for explicit commitment. | Fulfilled, broken, partial, withdrawn or unknown; transition only with supporting evidence/attributed report. | Remind about open commitments; label claimed fulfillment if unverified. |
| Quest | Objective, assignment source, acceptance, progress, completion/abandonment and evidence. | Update status, never infer completion from intent; preserve abandoned vs failed vs withdrawn. | State exactly what is pending/known and what evidence supports it. |
| Relationship | Per-player/per-NPC score, level and event ledger. | Apply bounded event changes once, based on evidence; preserve old score and reason. | Tune warmth, access or caution proportionally; no instant reset after serious harm. |
| Transaction | Item/service, quantity, terms, payment/debt/return state, receipt or source. | Reconcile with receipts or explicit reports; retain disputed versions pending review. | Recall only relevant terms; no invented prices, items or settlements. |
| Secret | Confidential content or protected fact, owner, permitted readers, consent and sensitivity. | Change access only with authorization by its owner; disclosure is an event, not a silent rewrite. | Minimize exposure; do not reveal to other players/NPCs; if uncertain, withhold and ask. |

## Proposed record

```json
{
  "memory_id": "mem_<stable-unique-id>",
  "player_id": "player_merchant_001",
  "npc_id": "merchant_01",
  "memory_type": "promise",
  "content": {"summary": "Player said they would return the compass", "status": "open", "source_kind": "player_statement"},
  "source_session": "MERCHANT_004_S1",
  "source_message": "MERCHANT_004_S1_M1",
  "importance": 0.7,
  "confidence": 0.6,
  "status": "reported_open",
  "created_at": "ISO-8601 UTC timestamp",
  "updated_at": "ISO-8601 UTC timestamp"
}
```

Importance and confidence are proposed bounded values from 0 to 1. Provenance must survive summarization. `source_message` should be assigned by the future ingestion layer; dataset scenario messages are not production IDs.

## Integrity rules

1. Never create a memory without a source turn, observation, or authorized system event. If retrieval returns nothing, say the NPC does not remember.
2. Enforce a compound scope for `(player_id, npc_id)` at query and write time; names are labels only.
3. Keep private NPC knowledge in that NPC's namespace. Never use another NPC's private notes as context without an explicit in-world sharing event.
4. Deduplicate by scope, type, normalized event identity and source; preserve new evidence as an update/version rather than a second conflicting fact.
5. A player may correct their own details, but cannot silently erase a witnessed event, forge consent, or rewrite another person's secret. Route disputes to attributed claims and review.
6. Store claims as `reported`, observations as `witnessed`, and corroborated facts with their corroboration. Do not treat a player assertion as verified.
7. Apply relationship changes only from authorized, evidenced events; clamp to 0–100, make one change per event, and keep an audit reason.
8. Secrets require owner/access policy and minimum necessary retrieval. Never put a secret into an unrelated NPC's prompt.
9. Resolve conflicts by retaining both sourced statements and marking the fact disputed; ask a clarifying question rather than guessing.
10. Apply retention, access, correction and deletion rules in the eventual product policy; this design alone is not a privacy implementation.
