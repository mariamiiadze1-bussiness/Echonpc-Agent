from __future__ import annotations

import html
from collections.abc import Callable

import streamlit as st


def render_message(role: str, content: str, name: str | None = None, avatar: str | None = None,
                   voice_control: Callable[[], str | None] | None = None) -> None:
    # Streamlit accepts an emoji or an image path here; decorative Unicode symbols
    # that are not classified as emoji are interpreted as filenames.
    avatar = avatar or ("🎭" if role == "assistant" else "👤")
    with st.chat_message(role, avatar=avatar):
        if name:
            st.markdown(f"<div class='message-speaker'>{html.escape(name)}</div>", unsafe_allow_html=True)
        if voice_control and role == "assistant":
            body, control = st.columns([18, 1], gap="small", vertical_alignment="top")
            with body:
                st.markdown(content)
            with control:
                result = voice_control()
            if result == "played":
                st.caption("AI voice generated with ElevenLabs.")
            elif result == "browser":
                st.caption("Using your browser’s built-in voice. If it does not start automatically, press play.")
            elif result == "unavailable":
                st.caption("Voice temporarily unavailable.")
        else:
            st.markdown(content)
