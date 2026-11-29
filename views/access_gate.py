from __future__ import annotations

from collections.abc import Callable

import streamlit as st


def render_access_gate(kind: str, render_auth_form: Callable[..., None]) -> None:
    """Show a sanitized, inert preview and the shared authentication form."""
    if kind == "export":
        preview = _export_preview()
        gate_id = "export"
    else:
        preview = _developer_preview()
        gate_id = "developer"

    with st.container(key="export-gate-shell"):
        st.markdown(preview, unsafe_allow_html=True)
        with st.container(key="export-gate-overlay"):
            with st.container(key="export-gate-dialog"):
                st.markdown(
                    """<div class="export-gate-message">
                      <svg class="export-gate-lock" viewBox="0 0 32 32" aria-hidden="true"><rect x="6.5" y="13" width="19" height="15" rx="2"/><path d="M10 13V9a6 6 0 0 1 12 0v4M16 19v4"/></svg>
                      <h2>Sign In Required</h2>
                      <p>Sign in or create an account to unlock persistent memory, advanced customization, and NPC export features.</p>
                    </div>""",
                    unsafe_allow_html=True,
                )
                render_auth_form(compact=True)
                st.button(
                    "Return to World Map",
                    key=f"access_gate_{gate_id}_return_map",
                    on_click=_return_to_world_map,
                    width="stretch",
                )
                if st.session_state.get("guest_session"):
                    st.caption("Guest conversations and memories stay temporary and are never copied into this account. Conversation text is sent to Groq for replies and stored in Supabase. Use a fictional alias; avoid sensitive information.")
                else:
                    st.caption("Conversation text is sent to Groq for replies and stored in Supabase. Use a fictional alias, avoid sensitive information, and reset stored data in Settings when needed.")


def _return_to_world_map() -> None:
    # Returning never migrates or clears the guest's temporary session.
    st.session_state.pop("pending_export_npc", None)
    st.session_state.pop("export_access_notice", None)
    st.session_state.pop("auth_return_page", None)
    st.session_state.page = "World Map"


def _developer_preview() -> str:
    return """<div class="export-gate-preview access-preview" aria-hidden="true">
      <div class="export-preview-top"><div><span>TRAVELER PROFILE · DEVELOPER ACCESS</span><h2>Your identity in the realm</h2></div><div class="export-preview-badge">PRIVATE · ACCOUNT</div></div>
      <div class="export-preview-rule"></div>
      <div class="export-preview-columns">
        <section><h3>Persistent world memory</h3>
          <label>Traveler alias</label><div class="export-preview-field">Your chosen alias</div>
          <label>Saved conversations</label><div class="export-preview-field export-preview-tall">Memories and relationships saved between visits…</div>
        </section>
        <section><h3>Developer tools</h3>
          <div class="export-preview-check">◈ &nbsp; Persistent NPC memory</div>
          <div class="export-preview-check">◈ &nbsp; Advanced customization</div>
          <div class="export-preview-check">◈ &nbsp; NPC export tools</div>
        </section>
      </div>
    </div>"""


def _export_preview() -> str:
    return """<div class="export-gate-preview" aria-hidden="true">
      <div class="export-preview-top"><div><span>DEVELOPER ACCESS · CHARACTER WORKSHOP</span><h2>NPC Export Studio</h2></div><div class="export-preview-badge">DRAFT · SESSION ONLY</div></div>
      <div class="export-preview-rule"></div>
      <div class="export-preview-columns">
        <section><h3>Character identity</h3>
          <label>Character name</label><div class="export-preview-field">Your character name</div>
          <label>Character role</label><div class="export-preview-field">A role in your world</div>
          <label>Personality description</label><div class="export-preview-field export-preview-tall">Describe the personality and manner of your NPC…</div>
          <label>Backstory</label><div class="export-preview-field export-preview-tall">Write a fictional history for your character…</div>
        </section>
        <section><h3>Memory capabilities</h3>
          <div class="export-preview-check">◈ &nbsp; Conversation memory</div><div class="export-preview-check">◈ &nbsp; Player decisions</div>
          <div class="export-preview-check">◈ &nbsp; Promises and quests</div><div class="export-preview-check">◈ &nbsp; Relationship history</div>
          <label>Initial trust score</label><div class="export-preview-range"><i></i></div>
          <div class="export-preview-rule"></div><div class="export-preview-download">⬇ &nbsp; Download character package</div>
        </section>
      </div>
    </div>"""
