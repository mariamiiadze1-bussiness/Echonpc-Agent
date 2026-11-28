from __future__ import annotations

import html
from datetime import datetime

import streamlit as st

from components.navigation import go
from services.authentication import VerifiedPlayer
from services.database import DatabaseUnavailable
from services.interfaces import MemoryStore
from services.memory import memory_display_label
from services.relationships import relationship_rules
from components.relationship_bar import render_relationship


def render_memory_journal(characters: dict, identity: VerifiedPlayer | None, store: MemoryStore | None) -> None:
    title, back = st.columns([4, 1], vertical_alignment="center")
    with title:
        st.markdown("<div class='eyebrow'>THE REALM’S ARCHIVE</div><h1 class='page-title compact-title'>The Chronicle of Echoes</h1>", unsafe_allow_html=True)
    with back:
        st.button("← Return to Map", key="journal_map", on_click=go, args=("World Map",), width="stretch")
    if store is None:
        st.info("Enter as a guest for a temporary journal, or use Developer Access for persistent memories.")
        st.button("Developer Access", on_click=go, args=("Player Profile",), key="journal_auth_link")
        return
    if getattr(store, "is_guest", False):
        st.info("This journal contains temporary guest memories. They are held only in this session and may disappear when it ends. Conversation text is sent to Groq for AI replies.")

    npc_options = {"All characters": None, **{profile["name"]: profile["npc_id"] for profile in characters.values()}}
    c1, c2, c3 = st.columns([1, 1, 1.5])
    with c1:
        selected_name = st.selectbox("Character", list(npc_options), key="journal_npc_filter")
    with c3:
        search = st.text_input("Search this journal", placeholder="Search source statements or notes", key="journal_search")

    try:
        npc_id = npc_options[selected_name]
        memories = store.list_memories(npc_id=npc_id, limit=300)
        relationships = store.all_relationships()
        relationship_events = store.list_relationship_events(npc_id=npc_id, limit=100)
        conversations = store.list_conversations(npc_id=npc_id, limit=40)
    except (DatabaseUnavailable, ValueError) as exc:
        st.error(str(exc) if isinstance(exc, DatabaseUnavailable) else "The selected character is not available.")
        return

    categories = sorted({memory_display_label(item["memory_type"]) for item in memories})
    with c2:
        selected_category = st.selectbox("Memory category", ["All categories", *categories], key="journal_category_filter")
    needle = search.casefold().strip()
    filtered = []
    for memory in memories:
        content = memory.get("content") or {}
        category = memory_display_label(memory["memory_type"])
        haystack = " ".join((category, memory.get("memory_key", ""), content.get("summary", ""), content.get("evidence_quote", ""))).casefold()
        if selected_category != "All categories" and category != selected_category:
            continue
        if needle and needle not in haystack:
            continue
        filtered.append(memory)
    st.markdown("<div class='chronicle-line'></div>", unsafe_allow_html=True)

    st.subheader("Relationship records")
    if not relationships:
        st.markdown("<div class='journal-empty'><h3>No relationship records yet.</h3><p>They are created when you visit a character.</p></div>", unsafe_allow_html=True)
    else:
        cols = st.columns(max(1, len(relationships)))
        for col, relationship in zip(cols, relationships):
            npc = characters.get(relationship["npc_id"], {"name": relationship["npc_id"]})
            with col:
                st.markdown(f"**{html.escape(npc['name'])}**")
                render_relationship(relationship_rules(), int(relationship["trust_score"]), illustrative=False)

    st.subheader("Relationship history")
    if not relationship_events:
        st.caption("No sourced relationship changes have been recorded.")
    else:
        for event in relationship_events:
            npc = characters.get(event["npc_id"], {"name": event["npc_id"]})
            evidence = html.escape(str(event.get("supporting_evidence", "")))
            change = int(event.get("trust_change", 0))
            st.markdown(
                f"**{html.escape(npc['name'])} · {change:+d} trust** · "
                f"{int(event.get('previous_trust_score', 0))} → {int(event.get('new_trust_score', 0))}  \n"
                f"<span class='trait-tag'>Direct message evidence · {evidence}</span>",
                unsafe_allow_html=True,
            )

    st.subheader("Remembered events")
    if not filtered:
        st.markdown("<div class='journal-empty'><div class='empty-sigil'>⌁</div><h3>Your chronicle is quiet.</h3><p>No stored memories match these filters. Records appear here only after the agent has saved evidence from a conversation.</p></div>", unsafe_allow_html=True)
    else:
        with st.container(height=480, key="actual-memory-records"):
            for memory in filtered:
                profile = characters.get(memory["npc_id"], {"name": memory["npc_id"]})
                content = memory.get("content") or {}
                title_text = memory_display_label(memory["memory_type"])
                status = memory.get("status", "reported").replace("_", " ")
                with st.container(border=True):
                    st.markdown(f"<div class='eyebrow'>{html.escape(profile['name'].upper())} · {html.escape(title_text.upper())}</div><h3>{html.escape(content.get('summary', title_text))}</h3><span class='trait-tag'>Status · {html.escape(status)}</span>", unsafe_allow_html=True)
                    evidence = content.get("evidence_quote", "")
                    if evidence:
                        st.text(f"Source statement: {evidence}")
                    st.caption(f"Source: player statement · not independently verified · AI extraction confidence: {float(memory.get('confidence', 0.0)):.2f} · importance: {float(memory.get('importance', 0.0)):.2f} · { _format_time(memory.get('created_at')) }")

    st.subheader("Previous encounters")
    if not conversations:
        st.caption("No saved conversations yet.")
    else:
        for conversation in conversations:
            npc = characters.get(conversation["npc_id"], {"name": conversation["npc_id"]})
            with st.expander(f"{npc['name']} · {_format_time(conversation.get('last_activity_at'))}"):
                try:
                    messages = store.conversation_messages(conversation["conversation_id"], conversation["npc_id"], limit=8)
                    for item in messages:
                        role_name = npc["name"] if item["role"] == "assistant" else "You"
                        st.markdown(f"**{html.escape(role_name)}:**")
                        st.text(item["content"])
                except DatabaseUnavailable as exc:
                    st.error(str(exc))


def _format_time(value: str | None) -> str:
    if not value:
        return "time unavailable"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone().strftime("%d %b %Y, %H:%M")
    except (ValueError, TypeError):
        return "time unavailable"
