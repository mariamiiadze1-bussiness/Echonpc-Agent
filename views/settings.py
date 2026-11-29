from __future__ import annotations

import streamlit as st

from components.navigation import go
from services.authentication import VerifiedPlayer, sign_out
from services.database import DatabaseUnavailable
from services.guest_memory import GuestMemoryStore
from services.interfaces import MemoryStore
from services.voice_preferences import (
    AUTO_PLAY_WIDGET_KEY,
    ENABLED_WIDGET_KEY,
    prepare_voice_preference_widgets,
    save_auto_play_preference as _save_auto_play_preference,
    save_voice_enabled_preference as _save_voice_enabled_preference,
)
from views.authentication import clear_local_auth_state


def render_settings(identity: VerifiedPlayer | None, store: MemoryStore | None) -> None:
    st.markdown("<div class='eyebrow'>JOURNEY SETTINGS</div><h1 class='settings-page-title'>Settings &amp; privacy</h1><p class='settings-page-lede'>Manage how EchoNPC looks, sounds and handles your data.</p>", unsafe_allow_html=True)
    st.session_state.setdefault("_reader_font_size_widget", st.session_state.get("reader_font_size_px", 17))

    with st.container(border=True, key="settings-reading-panel"):
        st.markdown("<div class='settings-panel-heading'><span>DISPLAY</span><h2>Reading text size</h2><p>Choose a comfortable size for descriptions and regular text.</p></div>", unsafe_allow_html=True)
        st.slider(
            "Body text size",
            min_value=15,
            max_value=21,
            step=1,
            format="%d px",
            key="_reader_font_size_widget",
            on_change=_save_reader_font_size,
            help="This preference lasts for this session. Headings and navigation keep their current size.",
        )

    # Streamlit deletes widget-owned state when this page is no longer rendered.
    # Keep the actual preferences under separate, non-widget session keys.
    prepare_voice_preference_widgets(st.session_state)

    with st.container(border=True, key="settings-voice-panel"):
        st.markdown("<div class='settings-panel-heading'><span>AUDIO</span><h2>NPC voices</h2><p>Choose whether to hear spoken character replies.</p></div>", unsafe_allow_html=True)
        voices_enabled = st.toggle(
            "Enable NPC Voices", key=ENABLED_WIDGET_KEY, on_change=_save_voice_enabled,
            help="Allow NPC replies to be spoken when you press a speaker button.",
        )
        st.toggle(
            "Automatic Voice Playback", key=AUTO_PLAY_WIDGET_KEY,
            on_change=_save_auto_play,
            disabled=not voices_enabled,
            help="Speak the newest NPC response after it appears. Browser autoplay may require the play button.",
        )

    with st.expander("Privacy & data details", expanded=False):
        if getattr(store, "is_guest", False):
            st.markdown("<div class='privacy-card'><strong>Guest session</strong><br>Your alias, conversations, memories and relationships are temporary. They stay in this Streamlit session and are not written to Supabase or local disk. They may disappear when the session ends. Player messages and retrieved memories are sent to Groq to generate replies. NPC reply text is sent to ElevenLabs when voice is played.</div>", unsafe_allow_html=True)
            st.caption(f"Guest turns used: {GuestMemoryStore(st.session_state).usage_counters()['turns']} of 20.")
        elif identity is None:
            st.markdown("<div class='privacy-card'><strong>Before you begin</strong><br>No conversation is stored until you enter as a guest or sign in. Messages are sent to Groq when you talk with an NPC. NPC reply text is sent to ElevenLabs when voice is played.</div>", unsafe_allow_html=True)
        else:
            st.markdown("<div class='privacy-card'><strong>Developer account</strong><br>Your alias, conversations, sourced memories and relationship scores are stored in your Supabase project until you reset or delete them. Conversation text and relevant retrieved context are sent to Groq for replies. NPC reply text is sent to ElevenLabs when voice is played; prompts, account email and memory records are not sent directly, though a reply may reflect prior context. Avoid entering real-world secrets or sensitive personal information.</div>", unsafe_allow_html=True)
        st.caption("NPC relationships are fictional game mechanics, not psychological measurements. Survey responses and researcher contact details are not used by the app.")

    if store is None:
        st.info("Enter as a guest to try temporary play, or use Developer Access for a persistent account.")
        st.button("Open Player Profile", on_click=go, args=("Player Profile",), key="settings_profile_link")
        return

    st.markdown("<h2 class='settings-data-title'>Data controls</h2>", unsafe_allow_html=True)
    if getattr(store, "is_guest", False):
        with st.expander("Reset guest memory", expanded=False):
            st.warning("This erases every guest conversation, memory, relationship and guest usage counter in this session. It does not affect any developer account.")
            confirm_guest = st.checkbox("I understand and want to reset this guest session.", key="confirm_reset_guest")
            if st.button("Reset guest memory", key="reset_guest_memory_button", type="primary", disabled=not confirm_guest):
                store.reset_memory()
                st.session_state.active_conversation_ids = {}
                st.session_state.pop("pending_turn", None)
                st.success("Guest memory was reset for this session.")
        return

    with st.expander("Reset all stored game data", expanded=False):
        st.warning("This permanently deletes your EchoNPC conversations, messages, memories and relationship history for every character. It keeps your account and alias. This cannot be undone.")
        confirm = st.checkbox("I understand and want to erase all EchoNPC game data.", key="confirm_reset_game_data")
        if st.button("Erase all game data", key="reset_game_data_button", type="primary", disabled=not confirm):
            try:
                store.reset_memory()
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


def _save_voice_enabled() -> None:
    _save_voice_enabled_preference(st.session_state)


def _save_auto_play() -> None:
    _save_auto_play_preference(st.session_state)


def _save_reader_font_size() -> None:
    st.session_state["reader_font_size_px"] = max(
        15, min(21, int(st.session_state.get("_reader_font_size_widget", 17)))
    )

