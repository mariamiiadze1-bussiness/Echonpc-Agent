from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
PORTRAITS = {"merchant_01": "aldric.webp", "knight_01": "valen.webp", "mage_01": "lyra.webp"}
ENVIRONMENTS = {"merchant_01": "tavern.webp", "knight_01": "castle.webp", "mage_01": "library.webp"}
DESCRIPTIONS = {
    "merchant_01": "A seasoned merchant who remembers every bargain, every debt and every promise. Earn his trust, and his doors may open to opportunities others never discover.",
    "knight_01": "A knight bound by honour and loyalty. Your courage may earn his respect, but betrayal will not easily be forgotten.",
    "mage_01": "A keeper of ancient knowledge and forgotten secrets. Your curiosity may earn her guidance, but careless words could close doors forever.",
}


def portrait_path(npc_id: str) -> Path:
    return ROOT / "assets" / "characters" / PORTRAITS[npc_id]


def environment_path(npc_id: str) -> Path:
    return ROOT / "assets" / "environments" / ENVIRONMENTS[npc_id]


def render_card(profile: dict, compact: bool = False) -> None:
    npc_id = profile["npc_id"]
    img = portrait_path(npc_id)
    if img.exists():
        st.image(str(img), width="stretch")
    st.markdown(f"<div class='character-card-copy'><div class='eyebrow'>THE REALM · {html.escape(profile['role'].upper())}</div><h3>{html.escape(profile['name'])}</h3><p>{html.escape(DESCRIPTIONS[npc_id])}</p></div>", unsafe_allow_html=True)
    traits = profile.get("personality_traits", profile.get("traits", []))
    st.markdown("<div class='tag-row'>" + "".join(f"<span class='trait-tag'>{html.escape(str(t))}</span>" for t in traits[:3]) + "</div>", unsafe_allow_html=True)
    st.caption("Memory focus · " + " · ".join(profile.get("memory_priorities", [])[:3]))
    st.caption("Relationship · not yet linked to a player record")
    if not compact:
        st.button(f"Speak with {profile['name']}", key=f"select_{npc_id}", type="primary", width="stretch", on_click=_select_character, args=(npc_id,))


def _select_character(npc_id: str) -> None:
    st.session_state.selected_npc = npc_id
    st.session_state.page = "NPC Interaction Room"
