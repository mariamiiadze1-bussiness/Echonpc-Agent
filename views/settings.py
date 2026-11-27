from __future__ import annotations

import streamlit as st

from components.navigation import go
from services.authentication import VerifiedPlayer, sign_out
from services.database import DatabaseUnavailable, PlayerStore
from views.authentication import clear_local_auth_state


def render_settings(identity: VerifiedPlayer | None) -> None:
    st.markdown("<div class='eyebrow'>JOURNEY SETTINGS</div><h1 class='page-title compact-title'>Settings &amp; privacy</h1><p class='page-lede'>Manage your account session and the game data stored for it.</p>", unsafe_allow_html=True)
    st.markdown("<div class='privacy-card'><strong>How EchoNPC handles data</strong><br>Supabase Auth verifies your account. EchoNPC stores your alias, conversations, sourced memory records and relationship scores in your Supabase project. The conversation and retrieved memories needed for a reply are sent to Groq. Your Auth email is not included in prompts. There is no automatic expiry configured: data remains until you reset it here, it is deleted from the Supabase project, or the project is removed. Do not enter real-world secrets or sensitive personal information.</div>", unsafe_allow_html=True)
    st.caption("The relationships are fictional game mechanics, not psychological measurements. Survey responses and researcher contact details are not used by this app.")
    if identity is None:
        st.info("Sign in to manage stored game data.")
        st.button("Open Player Profile", on_click=go, args=("Player Profile",), key="settings_profile_link")
        return

    with st.expander("Reset all stored game data", expanded=False):
        st.warning("This permanently deletes your EchoNPC conversations, messages, memories and relationship history for every character. It keeps your account and alias. This cannot be undone.")
        confirm = st.checkbox("I understand and want to erase all EchoNPC game data.", key="confirm_reset_game_data")
        if st.button("Erase all game data", key="reset_game_data_button", type="primary", disabled=not confirm):
            try:
                PlayerStore(identity).reset_all_game_data()
                st.session_state.active_conversation_ids = {}
                st.session_state.pop("pending_turn", None)
                st.success("Your stored EchoNPC game data was deleted.")
            except DatabaseUnavailable as exc:
                st.error(str(exc))
    st.divider()
    if st.button("Sign out", key="settings_sign_out"):
        sign_out(st.session_state.get("auth_tokens"))
        clear_local_auth_state()
        st.rerun()
