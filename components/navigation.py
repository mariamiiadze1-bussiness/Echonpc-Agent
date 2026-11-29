from __future__ import annotations

import base64
import html
from pathlib import Path

import streamlit as st

from services.authentication import sign_out

ROOT = Path(__file__).resolve().parents[1]
DESTINATIONS = {
    "Merchant’s Tavern": ("merchant_01", "NPC Interaction Room"),
    "Knight’s Castle": ("knight_01", "NPC Interaction Room"),
    "Mage’s Tower": ("mage_01", "NPC Interaction Room"),
    "Memory Archive": (None, "Memory Journal"),
    "Realm Entrance": (None, "Opening"),
}


def go(page: str) -> None:
    if page == "Player Profile":
        st.session_state.auth_return_page = page
    else:
        st.session_state.pop("auth_return_page", None)
    st.session_state.page = page


def travel_to(destination: str) -> None:
    npc_id, page = DESTINATIONS[destination]
    st.session_state.map_selected = destination
    if npc_id:
        st.session_state.selected_npc = npc_id
    st.session_state.page = page


def reset_temporary_state() -> None:
    """Clear navigation-only state; persisted messages are managed by the database."""
    st.session_state.player = None
    st.session_state.selected_npc = "merchant_01"
    st.session_state.send_feedback = ""
    st.session_state.page = "Opening"
    for key in ("entry_alias", "entry_email", "journal_demo", "journal_npc", "journal_category", "journal_search"):
        st.session_state.pop(key, None)


def render_navigation() -> None:
    logo = ROOT / "assets" / "branding" / "emblem.svg"
    logo_uri = "data:image/svg+xml;base64," + base64.b64encode(logo.read_bytes()).decode("ascii") if logo.exists() else ""
    left, right = st.columns([1.15, 3.85], vertical_alignment="center")
    with left:
        st.markdown(f'<div class="brand-lockup"><img src="{logo_uri}" alt=""><span>Echo<span class="brand-gold">NPC</span><small>Every choice leaves an echo</small></span></div>', unsafe_allow_html=True)
    with right:
        authenticated = bool(st.session_state.get("auth_tokens"))
        guest = bool(st.session_state.get("guest_session")) and not authenticated
        items = [("⌖", "World Map", "World Map"), ("⌘", "Archive", "Memory Journal"), ("♙", "Export NPC", "NPC Export Studio")]
        if authenticated:
            items.extend([("♧", "Profile", "Player Profile"), ("⚙", "Settings", "Settings")])
            items.append(("↪", "Log out", "__logout__"))
        elif guest:
            items.extend([("♙", "Developer Access", "Player Profile"), ("⚙", "Settings", "Settings"), ("↪", "Exit Guest", "__exit_guest__")])
        else:
            items.extend([("♙", "Developer Access", "Player Profile"), ("✧", "About", "About EchoNPC"), ("⚙", "Settings", "Settings")])
        cols = st.columns(len(items), gap="small")
        for col, (icon, label, page) in zip(cols, items):
            with col:
                if page == "__logout__":
                    st.button(f"{icon}  {label}", key="nav_logout", on_click=_logout, width="stretch")
                elif page == "__exit_guest__":
                    st.button(f"{icon}  {label}", key="nav_exit_guest", on_click=_exit_guest, width="stretch")
                elif page == "NPC Export Studio":
                    st.button(f"{icon}  {label}", key="nav_export", type="primary" if st.session_state.page == page else "secondary", on_click=_open_export, width="stretch")
                elif page == "Player Profile":
                    st.button(f"{icon}  {label}", key="nav_developer_access", type="primary" if st.session_state.page == page else "secondary", on_click=_open_developer_access, width="stretch")
                else:
                    st.button(f"{icon}  {label}", key=f"nav_{page}", type="primary" if st.session_state.page == page else "secondary", on_click=go, args=(page,), width="stretch")
    player = st.session_state.get("player")
    if player:
        alias = html.escape(str(player.get("alias", "Wanderer")))
        mode = "GUEST · TEMPORARY SESSION MEMORY" if guest else "DEVELOPER · MEMORIES SAVED BY NPC"
        st.markdown(f'<div class="session-ribbon"><span>{alias}</span><span>{mode}</span></div>', unsafe_allow_html=True)


def _open_export() -> None:
    st.session_state.pending_export_npc = st.session_state.get("selected_npc", "merchant_01")
    st.session_state.auth_return_page = "NPC Export Studio"
    st.session_state.page = "NPC Export Studio"


def _open_developer_access() -> None:
    st.session_state.auth_return_page = "Player Profile"
    st.session_state.page = "Player Profile"


def _exit_guest() -> None:
    _clear_game_session()
    st.session_state.page = "Opening"


def _logout() -> None:
    sign_out(st.session_state.get("auth_tokens"))
    _clear_game_session()
    st.session_state.page = "Opening"


def _clear_game_session() -> None:
    for key in (
        "guest_session", "auth_tokens", "verified_player", "player", "active_conversation_ids",
        "pending_turn", "pending_profile_alias", "pending_export_npc", "pending_export_config",
        "export_drafts", "export_preview", "export_test_state", "export_studio_initialized", "map_selected", "turn_notice",
        "export_access_notice", "auth_return_page", "guest_mode_notice",
    ):
        st.session_state.pop(key, None)


def render_scene_fade() -> None:
    st.markdown('<div class="scene-fade" aria-hidden="true"></div>', unsafe_allow_html=True)


def render_footer() -> None:
    st.markdown('<footer class="game-footer"><span>ECHONPC · A MEMORY SYSTEM PROTOTYPE</span><span>AI and storage require configured Groq and Supabase credentials.</span></footer>', unsafe_allow_html=True)
