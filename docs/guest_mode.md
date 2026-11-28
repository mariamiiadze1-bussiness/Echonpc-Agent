# Guest Mode

Guest Mode uses `st.session_state["guest_session"]` as its only storage. The session contains a random guest ID, alias, world location, separate NPC conversations/memories/relationships, and turn counters. The factory selects this store only when there is no verified Supabase identity and a guest session exists. It does not create a Supabase client or write a local data file.

Normal Streamlit reruns and internal navigation reuse the same session-state mapping, so opening the map, journal, settings, or another NPC preserves the guest's temporary state. A fresh conversation changes the active conversation ID but leaves memories attached to that NPC. A different Streamlit session gets a different random ID and independent data.

Streamlit session state is held server-side for the active Streamlit connection. It may be lost if the tab closes, the browser reloads, the server restarts, or the session expires. This is temporary memory, not a guarantee of persistence. Guest reset clears the conversations, memories, relationships, active conversation IDs, and usage counters after an explicit confirmation. Exiting guest mode discards the session from the app's local state.

Guest turns use the same `agent.orchestrator.process_turn()` logic as authenticated turns. Current messages and the retrieved NPC memories required for a reply are sent to Groq. Guest turns are limited to 20 per session and four per minute; each message is at most 1,000 characters. If both Groq dialogue requests fail, the UI shows a clearly marked character-themed retry notice; it is not stored as an NPC reply and cannot create a memory or change trust.

Run the isolated checks with `python -m pytest -q tests/test_guest_memory.py`. Hosted Groq behavior and Streamlit session behavior still need manual acceptance testing; the tests do not contact either service.
