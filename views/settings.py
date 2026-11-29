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
    st.markdown("<div class='eyebrow'>JOURNEY SETTINGS</div><h1 class='page-title compact-title'>Settings &amp; privacy</h1><p class='page-lede'>Manage this session and its stored game data.</p>", unsafe_allow_html=True)
    if getattr(store, "is_guest", False):
        st.markdown("<div class='privacy-card'><strong>Guest session privacy</strong><br>Your guest alias, conversations, memories and relationships stay temporarily in this Streamlit session and are not written to Supabase or local disk. Streamlit session state can reset if the tab closes, the browser reloads, the server restarts or the connection expires. Messages and retrieved guest memories are sent to Groq for AI inference. If NPC voice is used, the generated NPC reply text is also sent to ElevenLabs for speech. No session is guaranteed to persist after exit.</div>", unsafe_allow_html=True)
        st.caption(f"Temporary guest turns used: {GuestMemoryStore(st.session_state).usage_counters()['turns']} of 20.")
    elif identity is None:
        st.markdown("<div class='privacy-card'><strong>Session privacy</strong><br>No conversation is stored until you enter as a guest or authenticate with a developer account. Chat messages are sent to Groq when you use an NPC. If NPC voice is enabled, the generated NPC reply text is also sent to ElevenLabs when played.</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='privacy-card'><strong>Developer account data</strong><br>Supabase Auth verifies your account. EchoNPC stores your alias, conversations, sourced memory records and relationship scores in your Supabase project. The conversation and retrieved memories needed for a reply are sent to Groq. If NPC voice is used, the generated NPC reply text is sent to ElevenLabs for speech; the app does not send memory records or prompts directly to ElevenLabs, although a reply may reflect prior conversation context. Your Auth email is not included in prompts. There is no automatic expiry configured: data remains until you reset it here, it is deleted from the Supabase project, or the project is removed. Do not enter real-world secrets or sensitive personal information.</div>", unsafe_allow_html=True)
    st.caption("The relationships are fictional game mechanics, not psychological measurements. Survey responses and researcher contact details are not used by this app.")
    st.markdown("### Reading text size")
    st.caption("Adjust regular reading text across EchoNPC. Headings and navigation keep their current style. This preference lasts for this session.")
    st.session_state.setdefault("_reader_font_size_widget", st.session_state.get("reader_font_size_px", 17))
    st.slider(
        "Body text size",
        min_value=15,
        max_value=21,
        step=1,
        format="%d px",
        key="_reader_font_size_widget",
        on_change=_save_reader_font_size,
        help="Choose a comfortable size for descriptions, labels and other regular text.",
    )
    # Streamlit deletes widget-owned state when this page is no longer rendered.
    # Keep the actual preferences under separate, non-widget session keys.
    prepare_voice_preference_widgets(st.session_state)
    voices_enabled = st.toggle(
        "Enable NPC Voices", key=ENABLED_WIDGET_KEY, on_change=_save_voice_enabled,
        help="Allow NPC replies to be spoken with ElevenLabs when you press a speaker button.",
    )
    st.toggle(
        "Automatic Voice Playback", key=AUTO_PLAY_WIDGET_KEY,
        on_change=_save_auto_play,
        disabled=not voices_enabled,
        help="Speak only the newest NPC response after it appears. Browser autoplay may require the small play button.",
    )
    st.caption("When you play a reply, its cleaned text is sent to ElevenLabs for speech; the reply may reflect prior conversation context. The app does not send prompts, system instructions, memory records or account email directly to ElevenLabs. Voice audio by ElevenLabs.")
    if store is None:
        st.info("Enter as a guest to try temporary play, or use Developer Access for a persistent account.")
        st.button("Open Player Profile", on_click=go, args=("Player Profile",), key="settings_profile_link")
        return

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
