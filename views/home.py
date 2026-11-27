from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]


def render_home(characters: dict | None = None) -> None:
    image = ROOT / "assets" / "branding" / "realm-hero.webp"
    encoded = base64.b64encode(image.read_bytes()).decode("ascii") if image.exists() else ""
    background = f"data:image/webp;base64,{encoded}" if encoded else ""
    emblem = ROOT / "assets" / "branding" / "emblem.svg"
    emblem_uri = "data:image/svg+xml;base64," + base64.b64encode(emblem.read_bytes()).decode("ascii") if emblem.exists() else ""
    st.markdown(f'''<main class="opening-scene" style="--opening-art:url('{background}')">
      <div class="opening-grain"></div><div class="opening-copy">
        <img class="opening-emblem" src="{emblem_uri}" alt="EchoNPC emblem"/>
        <div class="opening-kicker">✦ &nbsp; A WORLD THAT REMEMBERS</div>
        <h1>Echo<span>NPC</span></h1><p>Every choice leaves an echo.</p>
        <div class="opening-note">A memory-aware RPG conversation · sign in to keep your story between visits</div>
      </div><div class="opening-seal">✦</div></main>''', unsafe_allow_html=True)
    enter, about = st.columns([1, 1], gap="small")
    with enter:
        st.button("Enter the Realm  ↗", key="opening_enter", type="primary", on_click=_open_map, width="stretch")
    with about:
        st.button("About EchoNPC", key="opening_about", on_click=_open_about, width="stretch")


def _open_map() -> None:
    st.session_state.page = "World Map"


def _open_about() -> None:
    st.session_state.page = "About EchoNPC"
