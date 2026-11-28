from __future__ import annotations

import base64
import html
import uuid

import streamlit as st

from agent.groq_client import AgentUnavailable
from agent.orchestrator import PreparedTurn, process_turn, validate_player_message
from agent.schemas import AgentOutputError
from components.character_card import environment_path, portrait_path
from components.dialogue_panel import render_message
from components.navigation import go
from components.relationship_bar import render_relationship
from services.authentication import VerifiedPlayer
from services.database import DatabaseUnavailable
from services.interfaces import MemoryStore
from services.relationships import relationship_rules

STARTERS = {
    "merchant_01": ["Introduce yourself", "Ask about his wares", "Offer help", "Does he remember you?"],
    "knight_01": ["Ask about his mission", "Offer your loyalty", "Ask about the kingdom", "Recall a promise"],
    "mage_01": ["Ask about ancient magic", "Share a secret", "A mysterious discovery", "Forbidden knowledge"],
}
SCENE_LABELS = {"merchant_01": "THE LANTERN LEDGER · MERCHANT’S HALL", "knight_01": "THE ASHEN MARCH · GREAT HALL", "mage_01": "THE DROWNED OBSERVATORY · ARCHIVE"}


def render_interaction_room(characters: dict, identity: VerifiedPlayer | None, store: MemoryStore | None) -> None:
    if store is None:
        st.info("Enter as a guest for temporary play, or use Developer Access for persistent memories.")
        guest, developer = st.columns(2)
        with guest:
            st.button("Enter as Guest", on_click=_enter_guest_from_room, key="room_guest_link", type="primary")
        with developer:
            st.button("Developer Access", on_click=go, args=("Player Profile",), key="room_auth_link")
        return
    selected = st.session_state.get("selected_npc", "merchant_01")
    if selected not in characters:
        selected = "merchant_01"
        st.session_state.selected_npc = selected
    profile = characters[selected]
    player = st.session_state.get("player") or {"alias": "Wanderer", "user_id": identity.user_id}
    try:
        record = store.get_or_create_profile(player.get("alias", "Wanderer"))
        alias = record["player_alias"]
        st.session_state.player = ({"guest_id": store.player_id, "alias": alias} if getattr(store, "is_guest", False)
                                   else {"user_id": identity.user_id, "alias": alias})
        active = st.session_state.setdefault("active_conversation_ids", {})
        conversation_id = active.get(selected)
        if not conversation_id:
            conversation = store.latest_conversation(selected) or store.create_conversation(selected)
            conversation_id = str(conversation["conversation_id"])
            active[selected] = conversation_id
        messages = store.conversation_messages(conversation_id, selected)
    except (DatabaseUnavailable, PermissionError, ValueError) as exc:
        st.error(str(exc) if isinstance(exc, (DatabaseUnavailable, PermissionError)) else "This NPC room is unavailable.")
        return

    st.markdown(f'<div class="room-heading"><span class="eyebrow">{SCENE_LABELS[selected]}</span><h1>{html.escape(profile["name"])}</h1><span>{html.escape(profile["role"])}</span></div>', unsafe_allow_html=True)
    panel_expanded = st.session_state.setdefault("memory_panel_expanded", False)
    left, center, right = st.columns([.92, 2.55 if panel_expanded else 3.35, 1.0 if panel_expanded else .24], gap="small")
    with left:
        portrait = portrait_path(selected)
        if portrait.exists():
            st.image(str(portrait), width=170)
        st.markdown(f'<div class="room-role">{html.escape(profile["role"])}</div><div class="room-voice">{html.escape(profile.get("voice", profile.get("speaking_style", "")))}</div>', unsafe_allow_html=True)
        st.button("← Return to Map", key="room_return_map", on_click=go, args=("World Map",), width="stretch")
        if st.button("Export this NPC", key=f"room_export_{selected}", width="stretch", disabled=bool(st.session_state.get("pending_turn"))):
            _request_export(selected, identity)
        if st.button("＋ Start New Conversation", key="room_new", width="stretch", disabled=bool(st.session_state.get("pending_turn"))):
            try:
                new_conversation = store.create_conversation(selected)
                active[selected] = str(new_conversation["conversation_id"])
                st.rerun()
            except DatabaseUnavailable as exc:
                st.error(str(exc))

    with center:
        _render_scene(profile)
        with st.container(height=350, border=True, key="conversation-history"):
            if not messages:
                st.markdown('<div class="empty-conversation"><span class="empty-sigil">✦</span><strong>The conversation has not begun.</strong><span>Write to the character to begin. Their saved memories will be scoped to your account and this NPC.</span></div>', unsafe_allow_html=True)
            else:
                for item in messages:
                    role = item["role"]
                    render_message(role, item["content"], name=alias if role == "user" else profile["name"])

        pending = st.session_state.get("pending_turn")
        if pending and pending.get("npc_id") != selected:
            st.warning(f"A response to {characters[pending['npc_id']]['name']} is still pending. Return to that character to retry it before sending another message.")
            if st.button(f"Return to {characters[pending['npc_id']]['name']}", key="pending_return"):
                st.session_state.selected_npc = pending["npc_id"]
                st.rerun()
        elif pending:
            st.warning("Your message is saved. The AI response or memory update did not finish; retrying uses the same turn ID to avoid duplicate writes.")
            if st.button("Retry this turn", key="retry_pending_turn", type="primary"):
                _process_pending(store, profile, alias)

        st.markdown('<div class="starter-label">A WORD TO BEGIN</div>', unsafe_allow_html=True)
        starter_cols = st.columns(2, gap="small")
        for index, starter in enumerate(STARTERS[selected]):
            with starter_cols[index % 2]:
                st.button(starter, key=f"starter_{selected}_{index}", width="stretch", disabled=bool(pending), on_click=_set_starter, args=(selected, starter))
        with st.form(f"message_form_{selected}", clear_on_submit=True):
            message = st.text_input("Your message", key=f"message_input_{selected}", placeholder=f"Write to {profile['name']}…", label_visibility="collapsed", max_chars=1000, disabled=bool(pending))
            send = st.form_submit_button("Send message  ↗", type="primary", width="stretch", disabled=bool(pending))
        if send:
            try:
                clean = validate_player_message(message)
                st.session_state.pending_turn = {
                    "turn_id": str(uuid.uuid4()), "npc_id": selected,
                    "conversation_id": conversation_id, "message": clean, "prepared": None,
                }
                _process_pending(store, profile, alias)
            except ValueError as exc:
                st.error(str(exc))

    with right:
        if panel_expanded:
            _render_memory_panel(store, selected)
        else:
            st.button("▤", key="memory_panel_open", help="Memory & Relationship", width="stretch", on_click=_set_memory_panel, args=(True,))
    notice = st.session_state.get("turn_notice")
    if notice and notice.get("npc_id") == selected:
        st.caption(f"Turn saved. New memory records: {notice['memories_saved']}." + (" Relationship updated." if notice["relationship_updated"] else ""))
        st.session_state.pop("turn_notice", None)
    if getattr(store, "is_guest", False):
        st.info("Guest memory is temporary in this session only. All NPC responses are AI-generated. Log in to unlock persistent memory, advanced features, and NPC export tools.")
    else:
        st.caption("Conversation and memory records are stored in Supabase. The current message and retrieved context are sent to Groq for the NPC reply.")


def _process_pending(store: MemoryStore, profile: dict, alias: str) -> None:
    pending = st.session_state.get("pending_turn")
    if not pending:
        return
    try:
        with st.spinner(f"{profile['name']} considers your words…"):
            result = process_turn(
                store=store, profile=profile, conversation_id=pending["conversation_id"],
                npc_id=pending["npc_id"], turn_id=pending["turn_id"],
                player_alias=alias, player_message=pending["message"], prepared=pending.get("prepared"),
                on_prepared=lambda prepared: _save_pending_prepared(prepared),
            )
        st.session_state.turn_notice = {
            "npc_id": pending["npc_id"], "memories_saved": result.memories_saved,
            "relationship_updated": result.relationship_updated,
        }
        st.session_state.pop("pending_turn", None)
        st.rerun()
    except (AgentUnavailable, AgentOutputError, DatabaseUnavailable, PermissionError, ValueError) as exc:
        if isinstance(exc, AgentOutputError):
            message = "The AI response failed structured safety validation. It was not saved. You can retry the same turn."
        else:
            message = str(exc)
        st.error(message)


def _save_pending_prepared(prepared: PreparedTurn) -> None:
    pending = st.session_state.get("pending_turn")
    if pending:
        pending["prepared"] = prepared
        st.session_state.pending_turn = pending


def _render_memory_panel(store: MemoryStore, npc_id: str) -> None:
    title, collapse = st.columns([5, 1], vertical_alignment="center", gap="small")
    with title:
        st.markdown("<div class='memory-panel-title'>✧ Memory &amp; Relationship</div>", unsafe_allow_html=True)
    with collapse:
        st.button("×", key="memory_panel_close", help="Collapse Memory & Relationship", width="stretch", on_click=_set_memory_panel, args=(False,))

    with st.container(height=430, border=True, key="memory-panel-content"):
        try:
            memories = store.list_memories(npc_id, limit=500)
            relationship = store.get_relationship(npc_id)
            st.caption(f"{len(memories)} saved memor{'y' if len(memories) == 1 else 'ies'}")
            if not memories:
                st.markdown('<div class="memory-empty"><div class="memory-seal">⌁</div><strong>No memories recorded for this character.</strong><p>Only sourced records from your messages appear here.</p></div>', unsafe_allow_html=True)
            else:
                for item in memories:
                    content = item.get("content") or {}
                    kind = html.escape(str(item.get("memory_type", "memory")).replace("_", " ").title())
                    status = html.escape(str(item.get("status", "reported")).replace("_", " "))
                    st.markdown(f"**{kind} · {status}**")
                    st.write(content.get("summary", "Recorded player statement."))
                    quote = content.get("evidence_quote", "")
                    if quote:
                        st.caption(f"Source: ‘{html.escape(str(quote))}’ · player-reported, not independently verified")
            render_relationship(relationship_rules(), int(relationship["trust_score"]), illustrative=False)
        except DatabaseUnavailable as exc:
            st.error(str(exc))


def _set_memory_panel(expanded: bool) -> None:
    st.session_state.memory_panel_expanded = expanded


def _render_scene(profile: dict) -> None:
    path = environment_path(profile["npc_id"])
    if path.exists():
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        style = f"background-image:linear-gradient(0deg,rgba(7,9,8,.86),rgba(7,9,8,.12)),url('data:image/webp;base64,{encoded}');"
    else:
        style = "background:linear-gradient(120deg,#14251f,#0b0d10);"
    st.markdown(f'<section class="scene-banner" style="{style}"><span>{SCENE_LABELS[profile["npc_id"]]}</span></section>', unsafe_allow_html=True)


def _set_starter(npc_id: str, starter: str) -> None:
    st.session_state[f"message_input_{npc_id}"] = starter


def _request_export(npc_id: str, identity: VerifiedPlayer | None) -> None:
    st.session_state.pending_export_npc = npc_id
    if identity is None:
        st.session_state.export_access_notice = True
        st.session_state.page = "Player Profile"
    else:
        st.session_state.page = "NPC Export Studio"
    st.rerun()


def _enter_guest_from_room() -> None:
    from services.guest_memory import GuestMemoryStore
    store = GuestMemoryStore(st.session_state)
    st.session_state.player = {"guest_id": store.guest_id, "alias": store.alias}
    st.session_state.page = "World Map"
