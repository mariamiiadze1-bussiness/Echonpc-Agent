from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from components.navigation import travel_to

ROOT = Path(__file__).resolve().parents[1]
LOCATIONS = [
    ("Merchant’s Tavern", "♨", "merchant"),
    ("Knight’s Castle", "♜", "castle"),
    ("Mage’s Tower", "✧", "tower"),
    ("Memory Archive", "⌘", "archive"),
    ("Realm Entrance", "⌖", "entrance"),
]


def render_world_map() -> None:
    map_path = ROOT / "assets" / "branding" / "realm-map.svg"
    map_svg = map_path.read_text(encoding="utf-8") if map_path.exists() else ""
    encoded = base64.b64encode(map_svg.encode("utf-8")).decode("ascii") if map_svg else ""
    if encoded:
        st.markdown(f"<style>.st-key-world-map-layout{{--realm-map-art:url('data:image/svg+xml;base64,{encoded}');background-image:var(--realm-map-art);background-position:center;background-size:cover}}</style>", unsafe_allow_html=True)
    st.markdown('<div class="map-heading"><div><div class="eyebrow">CHOOSE YOUR DESTINATION</div><h1>The Realm of Echoes</h1></div><span>✦ &nbsp; FIVE PATHS AWAIT</span></div>', unsafe_allow_html=True)

    with st.container(key="world-map-layout"):
        st.markdown('<div class="map-mobile-art-space" aria-hidden="true"></div>', unsafe_allow_html=True)
        for name, icon, key in LOCATIONS:
            with st.container(key=f"map-location-{key}"):
                selected = st.session_state.get("map_selected") == name
                st.button(f"{icon}  {name}", key=f"map_pick_{key}", type="primary" if selected else "secondary", on_click=_select_destination, args=(name,), width="stretch")

    selected_name = st.session_state.get("map_selected")
    if selected_name:
        selected = next((item for item in LOCATIONS if item[0] == selected_name), None)
        if selected:
            st.button(f"Travel to {selected[0]}  →", key="map_travel", type="primary", on_click=travel_to, args=(selected[0],), width="stretch")
    else:
        st.caption("Choose a glowing waypoint to reveal its path.")


def _select_destination(destination: str) -> None:
    st.session_state.map_selected = destination
