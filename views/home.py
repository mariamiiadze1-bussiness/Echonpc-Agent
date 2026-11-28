from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from services.guest_memory import GuestMemoryStore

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
        <div class="opening-note">A memory-aware RPG conversation · play now as a guest or unlock developer exports</div>
      </div><div class="opening-seal">✦</div></main>''', unsafe_allow_html=True)
    st.text_input("Traveler alias", key="opening_guest_alias", max_chars=40, placeholder="Choose a name or leave blank")
    st.caption("Guest memories stay temporarily in this browser session and are sent to Groq for AI replies. They are not saved to Supabase and may disappear if the session ends.")
    enter, developer, about = st.columns([1.25, 1.25, .8], gap="small")
    with enter:
        st.button("Enter as Guest  ↗", key="opening_enter", type="primary", on_click=_enter_guest, width="stretch")
    with developer:
        st.button("Developer Access", key="opening_developer", on_click=_open_developer, width="stretch")
    with about:
        st.button("About EchoNPC", key="opening_about", on_click=_open_about, width="stretch")


def _open_map() -> None:
    st.session_state.page = "World Map"


def _enter_guest() -> None:
    alias = st.session_state.get("opening_guest_alias", "")
    store = GuestMemoryStore(st.session_state, alias=alias or "Wanderer")
    st.session_state.guest_mode_notice = True
    st.session_state.player = {"guest_id": store.guest_id, "alias": store.alias}
    st.session_state.page = "World Map"


def _open_developer() -> None:
    st.session_state.page = "Player Profile"


def _open_about() -> None:
    st.session_state.page = "About EchoNPC"
