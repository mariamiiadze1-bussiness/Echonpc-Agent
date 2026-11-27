from __future__ import annotations

import streamlit as st

from components.character_card import render_card


def render_character_selection(characters: dict) -> None:
    st.markdown("<div class='eyebrow'>CHOOSE YOUR FIRST ENCOUNTER</div><h1 class='page-title'>The realm is listening.</h1><p class='page-lede'>Each character has a different history, voice and threshold for trust.</p>", unsafe_allow_html=True)
    if not st.session_state.player:
        st.info("You can explore without an identity, or enter a temporary name before continuing.")
        st.button("Add a temporary player name", on_click=_go_entry, type="primary")
    cols = st.columns(3, gap="large")
    for col, profile in zip(cols, characters.values()):
        with col:
            with st.container(border=True):
                render_card(profile)


def _go_entry() -> None:
    st.session_state.page = "Enter the Realm"
