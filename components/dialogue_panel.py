from __future__ import annotations

import html
import streamlit as st


def render_message(role: str, content: str, name: str | None = None, avatar: str | None = None) -> None:
    # Streamlit accepts an emoji or an image path here; decorative Unicode symbols
    # that are not classified as emoji are interpreted as filenames.
    avatar = avatar or ("🎭" if role == "assistant" else "👤")
    with st.chat_message(role, avatar=avatar):
        if name:
            st.markdown(f"<div class='message-speaker'>{html.escape(name)}</div>", unsafe_allow_html=True)
        st.markdown(content)
