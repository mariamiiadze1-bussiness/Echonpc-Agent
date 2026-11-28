from __future__ import annotations

import html
import logging

import streamlit as st

from services.authentication import AuthenticationError, AuthTokens, VerifiedPlayer, sign_in, sign_out, sign_up
from services.database import DatabaseUnavailable, PlayerStore


logger = logging.getLogger(__name__)


def render_player_entry(identity: VerifiedPlayer | None) -> None:
    st.markdown("<div class='eyebrow'>TRAVELER PROFILE</div><h1 class='page-title'>Your identity in the realm.</h1>", unsafe_allow_html=True)
    if identity is None:
        _render_sign_in_or_register()
        return

    try:
        store = PlayerStore(identity)
        profile = store.get_or_create_profile()
    except DatabaseUnavailable as exc:
        st.error(str(exc))
        st.info("Your Supabase Auth session is active, but the profile database is not ready. Complete the setup in docs/supabase_setup.md.")
        return

    st.markdown(f"<p class='page-lede'>Signed in as <strong>{html.escape(profile['player_alias'])}</strong>. Your verified Supabase Auth user ID scopes your memories; the alias is only a display name.</p>", unsafe_allow_html=True)
    st.caption("Email address is used by Supabase Auth only. It is not stored in the EchoNPC profile table or sent to Groq.")
    with st.form("profile_alias_form"):
        alias = st.text_input("Traveler alias", value=profile["player_alias"], max_chars=40)
        save_alias = st.form_submit_button("Save alias", type="primary")
    if save_alias:
        try:
            updated = store.update_alias(alias)
            st.session_state.player = {"user_id": identity.user_id, "alias": updated["player_alias"]}
            st.success("Your alias was saved.")
            st.rerun()
        except (ValueError, DatabaseUnavailable) as exc:
            st.error(str(exc))
    st.divider()
    if st.button("Sign out", key="profile_sign_out"):
        sign_out(st.session_state.get("auth_tokens"))
        clear_local_auth_state()
        st.rerun()


def _render_sign_in_or_register() -> None:
    st.markdown("<p class='page-lede'>Create an account or sign in to keep your NPC memories between visits.</p>", unsafe_allow_html=True)
    if st.session_state.get("pending_export_npc") or st.session_state.get("export_access_notice"):
        st.warning("Exporting a portable NPC requires developer access. Your current guest conversation and memories will stay temporary and will not be copied into the account.")
        st.caption("After authentication, EchoNPC will open Export Studio with the selected NPC. Any optional memory migration would require a separate explicit consent step; this prototype does not migrate guest memories.")
    mode = st.radio("Account action", ["Sign in", "Create account"], horizontal=True, key="auth_mode")
    with st.form("supabase_auth_form", clear_on_submit=False):
        email = st.text_input("Email address", max_chars=254, autocomplete="email")
        password = st.text_input("Password", type="password", max_chars=128, autocomplete="current-password" if mode == "Sign in" else "new-password")
        alias = ""
        if mode == "Create account":
            alias = st.text_input("Traveler alias", max_chars=40, placeholder="e.g. Rowan")
            st.caption("Use at least 12 characters for your password. Supabase Auth stores password hashes; EchoNPC never stores your password.")
        submitted = st.form_submit_button("Sign in" if mode == "Sign in" else "Create account", type="primary", width="stretch")
    if not submitted:
        st.markdown("<div class='privacy-card'><strong>Before you begin</strong><br>Your conversation text is sent to Groq to generate NPC replies and stored in Supabase with your account. Use a fictional alias and avoid entering real secrets or sensitive personal information. You can reset stored game data in Settings.</div>", unsafe_allow_html=True)
        return
    try:
        if mode == "Sign in":
            tokens = sign_in(email, password)
        else:
            if len(alias.strip()) < 2:
                st.error("Enter a traveler alias with at least two characters.")
                return
            tokens = sign_up(email, password)
            if tokens is None:
                st.info("Supabase returned no sign-in session. If email confirmation is enabled, confirm the address first. If it is disabled, check the app's Supabase settings or try signing in if this account already exists.")
                return
        st.session_state.auth_tokens = tokens.as_dict()
        st.session_state.player = None
        st.session_state.active_conversation_ids = {}
        st.session_state.pop("pending_turn", None)
        st.session_state.pop("map_selected", None)
        # Alias storage is a separate server-side profile write after Supabase Auth verifies the account.
        st.session_state.pending_profile_alias = alias.strip() if mode == "Create account" else ""
        st.session_state.page = "World Map"
        st.rerun()
    except AuthenticationError as exc:
        st.error(str(exc))


def clear_local_auth_state() -> None:
    for key in (
        "auth_tokens", "player", "active_conversation_ids", "pending_turn", "pending_profile_alias", "verified_player",
        "guest_session", "pending_export_npc", "pending_export_config", "export_drafts", "export_preview",
        "export_test_state", "export_studio_initialized", "export_access_notice", "map_selected", "turn_notice", "guest_mode_notice",
    ):
        st.session_state.pop(key, None)
    st.session_state.page = "Opening"


def finish_pending_profile_alias(identity: VerifiedPlayer) -> None:
    alias = st.session_state.get("pending_profile_alias", "")
    if not alias:
        return
    try:
        store = PlayerStore(identity)
        store.get_or_create_profile()
        store.update_alias(alias)
        st.session_state.pop("pending_profile_alias", None)
    except (DatabaseUnavailable, ValueError):
        # Do not block Auth or discard the alias: the next app rerun can retry profile setup.
        logger.warning("Profile alias setup deferred after successful Supabase Auth; player can retry from Player Profile.")
        st.session_state.profile_setup_notice = "Account created, but the alias could not yet be saved. Set it on your Profile page."
