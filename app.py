"""EchoNPC Streamlit application with verified player identity and persistent NPC memory."""
from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from components.navigation import render_footer, render_navigation, render_scene_fade
from data_access import load_characters
from services.authentication import AuthenticationError, VerifiedPlayer, verify_session
from services.configuration import load_runtime_secrets
from services.database import DatabaseUnavailable, SupabaseMemoryStore
from services.guest_memory import GuestMemoryStore
from services.store_factory import select_memory_store
from services.voice_preferences import initialize_voice_preferences
from views.about import render_about
from views.authentication import finish_pending_profile_alias, render_player_entry
from views.home import render_home
from views.interaction_room import render_interaction_room
from views.memory_journal import render_memory_journal
from views.settings import render_settings
from views.export_studio import render_export_studio
from views.world_map import render_world_map

st.set_page_config(page_title="EchoNPC — Every choice leaves an echo", page_icon="✦", layout="wide", initial_sidebar_state="collapsed")
st.session_state.setdefault("reader_font_size_px", 17)

ROOT = Path(__file__).resolve().parent
with (ROOT / "styles" / "global.css").open(encoding="utf-8") as css_file:
    stylesheet = css_file.read()
font_source = "local('MedievalSharp'),local('MedievalSharp Regular')"
for font_name, mime_type, font_format in (
    ("MedievalSharp-Regular.woff2", "font/woff2", "woff2"),
    ("MedievalSharp-Regular.woff", "font/woff", "woff"),
    ("MedievalSharp.ttf", "font/ttf", "truetype"),
    ("MedievalSharp-Regular.otf", "font/otf", "opentype"),
):
    font_path = ROOT / "assets" / "fonts" / font_name
    if font_path.is_file():
        encoded_font = base64.b64encode(font_path.read_bytes()).decode("ascii")
        font_source = f"url(data:{mime_type};base64,{encoded_font}) format('{font_format}')"
        break
stylesheet = stylesheet.replace("__HEADING_FONT_SOURCE__", font_source)
reader_font_size_px = max(15, min(21, int(st.session_state.get("reader_font_size_px", 17))))
stylesheet = stylesheet.replace("__BODY_FONT_SIZE__", f"{reader_font_size_px}px")
st.markdown("<style>" + stylesheet + "</style>", unsafe_allow_html=True)

load_runtime_secrets()
initialize_voice_preferences(st.session_state)
characters = load_characters()
st.session_state.setdefault("page", "Opening")
st.session_state.setdefault("selected_npc", "merchant_01")
st.session_state.setdefault("player", None)
st.session_state.setdefault("active_conversation_ids", {})
st.session_state.setdefault("pending_turn", None)

identity: VerifiedPlayer | None = None
tokens = st.session_state.get("auth_tokens")
if tokens:
    try:
        identity, refreshed = verify_session(tokens)
        st.session_state.auth_tokens = refreshed.as_dict()
        finish_pending_profile_alias(identity)
        auth_destination = st.session_state.pop("auth_return_page", None)
        if st.session_state.get("pending_export_npc"):
            st.session_state.page = "NPC Export Studio"
        elif auth_destination in {"Player Profile", "NPC Export Studio"}:
            st.session_state.page = auth_destination
        current_player = st.session_state.get("player") or {}
        if current_player.get("user_id") != identity.user_id:
            try:
                profile = SupabaseMemoryStore(identity).get_or_create_profile()
                alias = profile["player_alias"]
            except DatabaseUnavailable:
                alias = "Wanderer"
            st.session_state.player = {"user_id": identity.user_id, "alias": alias}
        st.session_state.verified_player = identity
    except AuthenticationError as exc:
        st.session_state.pop("auth_tokens", None)
        st.session_state.pop("verified_player", None)
        st.session_state.player = None
        st.session_state.active_conversation_ids = {}
        st.session_state.auth_notice = str(exc)
else:
    st.session_state.pop("verified_player", None)
    if st.session_state.get("guest_session"):
        guest_store = GuestMemoryStore(st.session_state)
        st.session_state.player = {"guest_id": guest_store.guest_id, "alias": guest_store.alias}
    else:
        st.session_state.active_conversation_ids = {}
        st.session_state.pop("pending_turn", None)
        st.session_state.player = None

auth_notice = st.session_state.pop("auth_notice", "")
if auth_notice:
    st.info(auth_notice)

page = st.session_state.page
store = select_memory_store(identity, st.session_state)
if store is not None and getattr(store, "is_guest", False):
    store.set_location(page)
if page == "Opening":
    render_home(characters)
    st.markdown('<div class="opening-bottom-note">A TALE OF MEMORY · PROMISE · CONSEQUENCE</div>', unsafe_allow_html=True)
else:
    render_navigation()
    render_scene_fade()
    page = st.session_state.page
    if page == "World Map":
        render_world_map()
    elif page == "Player Profile":
        render_player_entry(identity)
    elif page == "NPC Interaction Room":
        render_interaction_room(characters, identity, store)
    elif page == "Memory Journal":
        render_memory_journal(characters, identity, store)
    elif page == "NPC Export Studio":
        render_export_studio(identity, characters)
    elif page == "About EchoNPC":
        render_about()
    elif page == "Settings":
        render_settings(identity, store)
    else:
        st.session_state.page = "World Map"
        st.rerun()
    render_footer()
