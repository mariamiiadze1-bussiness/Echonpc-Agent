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
                st.button(
                    f"{icon}  {name}", key=f"map_pick_{key}",
                    type="primary" if selected else "secondary",
                    on_click=_select_destination, args=(name,),
                    help="Double-click to enter.", width="stretch",
                )
        with st.container(key="map-navigation-actions"):
            for name, _icon, key in LOCATIONS:
                st.button("Select location", key=f"map-select-action-{key}", on_click=_select_destination, args=(name,))
                st.button("Enter location", key=f"map-enter-action-{key}", on_click=travel_to, args=(name,))
    st.html(_map_navigation_script(), unsafe_allow_javascript=True)


def _select_destination(destination: str) -> None:
    st.session_state.map_selected = destination


def _map_navigation_script() -> str:
    """Capture map clicks before Streamlit reruns, then submit one hidden action."""
    return """<script>
(() => {
  if (window.__echonpcMapNavigationInstalled) return;
  window.__echonpcMapNavigationInstalled = true;
  const threshold = 460;
  let pending = null;
  const locationButton = (target) => target instanceof Element ? target.closest('[class*="st-key-map-location-"] button') : null;
  const locationKey = (button) => {
    const wrapper = button?.closest('[class*="st-key-map-location-"]');
    const match = wrapper && [...wrapper.classList].map(value => value.match(/^st-key-map-location-(merchant|castle|tower|archive|entrance)$/)).find(Boolean);
    return match ? match[1] : null;
  };
  const selectVisually = (key) => {
    document.querySelectorAll('[class*="st-key-map-location-"]').forEach((wrapper) => {
      const current = [...wrapper.classList].some(value => value === `st-key-map-location-${key}`);
      wrapper.dataset.mapSelected = current ? 'true' : 'false';
      const button = wrapper.querySelector('button');
      if (button) {
        button.classList.toggle('map-local-selected', current);
      }
    });
  };
  const activate = (action, key) => {
    pending = null;
    const control = document.querySelector(`.st-key-map-${action}-action-${key} button`);
    if (control && document.querySelector('.st-key-world-map-layout')) control.click();
  };
  document.addEventListener('click', (event) => {
    const button = locationButton(event.target);
    const key = locationKey(button);
    if (!key) {
      if (pending && !event.target.closest?.('.st-key-map-navigation-actions')) {
        clearTimeout(pending.timer);
        pending = null;
      }
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    event.stopImmediatePropagation();
    const now = performance.now();
    selectVisually(key);
    if (event.detail === 0) {
      if (pending) clearTimeout(pending.timer);
      activate('enter', key);
      return;
    }
    if (pending && pending.key === key && now - pending.at <= threshold) {
      clearTimeout(pending.timer);
      activate('enter', key);
      return;
    }
    if (pending) clearTimeout(pending.timer);
    pending = {key, at: now, timer: setTimeout(() => activate('select', key), threshold)};
  }, true);
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter') return;
    const button = locationButton(event.target);
    const key = locationKey(button);
    if (!key) return;
    event.preventDefault();
    event.stopPropagation();
    event.stopImmediatePropagation();
    if (pending) clearTimeout(pending.timer);
    selectVisually(key);
    activate('enter', key);
  }, true);
})();
</script>"""

