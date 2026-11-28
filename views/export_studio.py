from __future__ import annotations

import html
import json
import re
from typing import Any

import streamlit as st

from agent.orchestrator import prepare_turn
from services.authentication import VerifiedPlayer, is_verified_player
from services.exporting import (
    NPC_MEMORY_CATEGORIES, build_character_payload, build_export_files, build_system_prompt,
    build_zip, default_export_config, memory_types_for, validate_export_config,
)


def render_export_studio(identity: VerifiedPlayer | None, characters: dict[str, dict[str, Any]]) -> None:
    """Authenticated-only export UI; all downloads are constructed server-side."""
    if not is_verified_player(identity):
        _render_guest_access_restriction()
        return
    st.markdown("<div class='eyebrow'>DEVELOPER ACCESS · PORTABLE CHARACTER PACKAGES</div><h1 class='page-title compact-title'>NPC Export Studio</h1><p class='page-lede'>Shape an original configuration for your game backend. Exports never include player conversations, memories, credentials, or the held-out evaluation set.</p>", unsafe_allow_html=True)

    npc_ids = list(characters)
    if not npc_ids:
        st.error("No NPC templates are available.")
        return
    if not st.session_state.get("export_studio_initialized"):
        pending = st.session_state.get("pending_export_npc")
        st.session_state.export_selected_npc = pending if pending in characters else npc_ids[0]
        st.session_state.export_studio_initialized = True
        st.session_state.pop("pending_export_npc", None)
    selected = st.selectbox(
        "NPC library", npc_ids,
        format_func=lambda npc_id: f"{characters[npc_id]['name']} — {characters[npc_id]['role']}",
        key="export_selected_npc",
    )
    profile = characters[selected]
    defaults = default_export_config(profile)
    keys = _widget_keys(selected)
    _seed_widget_state(keys, defaults)

    st.markdown("<div class='chronicle-line'></div>", unsafe_allow_html=True)
    left, right = st.columns([1.2, .8], gap="large")
    with left:
        st.subheader("Character identity")
        name = st.text_input("Character name", key=keys["character_name"], max_chars=60)
        role = st.text_input("Character role", key=keys["character_role"], max_chars=100)
        personality = st.text_area("Personality description", key=keys["personality_description"], max_chars=6000, height=100)
        backstory = st.text_area("Backstory", key=keys["backstory"], max_chars=6000, height=150)
        style = st.text_area("Speaking style", key=keys["speaking_style"], max_chars=6000, height=100)
        setting = st.text_input("Game setting", key=keys["game_setting"], max_chars=250)
        boundary_text = st.text_area("Behavioural boundaries · one per line", key=keys["behavioural_boundaries"], max_chars=3600, height=150)
    with right:
        st.subheader("Memory capabilities")
        capability_labels = {
            "player_identity": "Player identity",
            "conversation_memory": "Conversation memory",
            "player_decisions": "Player decisions",
            "promises": "Promises",
            "quests": "Quests",
            "relationships": "Relationship history memory",
            "character_specific": "Character-specific categories",
        }
        capability_values = {}
        for capability, label in capability_labels.items():
            capability_values[capability] = st.checkbox(label, key=keys[f"cap_{capability}"])
        category_options = NPC_MEMORY_CATEGORIES[selected]
        selected_categories = st.multiselect(
            "Character memory categories", category_options, key=keys["character_memory_categories"],
            disabled=not capability_values["character_specific"],
            help="These categories are passed into the exported runtime's allowed memory types.",
        )
        trust = st.slider("Initial trust score", min_value=0, max_value=100, key=keys["initial_trust_score"])
        relationships_enabled = st.checkbox("Enable relationship updates", key=keys["relationships_enabled"])
        st.caption("Only a trust event validated by the game backend can use the configurable event rules. Player self-reports do not update trust.")
        rule_values = {}
        for event, label in (
            ("unauthorized_access_attempt", "Unauthorized access attempt"),
            ("promise_kept", "Verified promise kept"),
            ("promise_broken", "Verified promise broken"),
            ("quest_completed", "Verified quest completed"),
        ):
            rule_values[event] = st.number_input(label, min_value=-25, max_value=25, step=1,
                                                 key=keys[f"rule_{event}"], disabled=not relationships_enabled)

    raw_config = {
        "npc_id": selected,
        "character_name": name,
        "character_role": role,
        "personality_description": personality,
        "backstory": backstory,
        "speaking_style": style,
        "game_setting": setting,
        "behavioural_boundaries": [line.strip() for line in boundary_text.splitlines() if line.strip()],
        "initial_trust_score": trust,
        "memory_capabilities": capability_values,
        "character_memory_categories": selected_categories,
        "relationships_enabled": relationships_enabled,
        "relationship_rules": rule_values,
    }
    try:
        config = validate_export_config(raw_config, profile)
    except ValueError as exc:
        st.error(str(exc))
        return
    st.session_state.setdefault("export_drafts", {})[selected] = config
    payload = build_character_payload(config)
    files = build_export_files(config, identity)
    zip_content = build_zip(config, identity)
    slug = _slug(config["character_name"])

    preview_tab, test_tab, package_tab = st.tabs(["Export preview", "Temporary dialogue test", "Downloads"])
    with preview_tab:
        st.caption("This draft exists only in your current browser session and does not overwrite EchoNPC's demonstration NPC profiles.")
        st.json(payload, expanded=False)
        with st.expander("Generated system prompt"):
            st.code(build_system_prompt(config), language="text")
        if st.button("Reset to Original", key=f"export_reset_{selected}", on_click=_reset_draft, args=(selected, defaults)):
            pass
    with test_tab:
        _render_temporary_test(selected, profile, config)
    with package_tab:
        st.markdown("Downloads contain only this character configuration and original synthetic examples. No live player data or secrets are packaged.")
        c1, c2, c3 = st.columns(3)
        with c1:
            st.download_button("Download JSON", data=files["character.json"], file_name=f"character_{slug}.json", mime="application/json", key=f"download_json_{selected}", on_click="ignore")
        with c2:
            st.download_button("Download text prompt", data=files["system_prompt.txt"], file_name=f"system_prompt_{slug}.txt", mime="text/plain", key=f"download_prompt_{selected}", on_click="ignore")
        with c3:
            st.download_button("Download complete ZIP", data=zip_content, file_name=f"{slug}-npc-package.zip", mime="application/zip", key=f"download_zip_{selected}", type="primary", on_click="ignore")
        st.caption("Licensing status: pending. No commercial licence or redistribution rights are granted.")


def _widget_keys(npc_id: str) -> dict[str, str]:
    prefix = f"export_{npc_id}"
    fields = ["character_name", "character_role", "personality_description", "backstory", "speaking_style", "game_setting", "behavioural_boundaries", "character_memory_categories", "initial_trust_score", "relationships_enabled"]
    fields.extend(f"cap_{key}" for key in ("player_identity", "conversation_memory", "player_decisions", "promises", "quests", "relationships", "character_specific"))
    fields.extend(f"rule_{event}" for event in ("unauthorized_access_attempt", "promise_kept", "promise_broken", "quest_completed"))
    return {key: f"{prefix}_{key}" for key in fields}


def _seed_widget_state(keys: dict[str, str], defaults: dict[str, Any]) -> None:
    for field in ("character_name", "character_role", "personality_description", "backstory", "speaking_style", "game_setting"):
        st.session_state.setdefault(keys[field], defaults[field])
    st.session_state.setdefault(keys["behavioural_boundaries"], "\n".join(defaults["behavioural_boundaries"]))
    for capability, enabled in defaults["memory_capabilities"].items():
        st.session_state.setdefault(keys[f"cap_{capability}"], enabled)
    st.session_state.setdefault(keys["character_memory_categories"], defaults["character_memory_categories"])
    st.session_state.setdefault(keys["initial_trust_score"], defaults["initial_trust_score"])
    st.session_state.setdefault(keys["relationships_enabled"], defaults["relationships_enabled"])
    for event, value in defaults["relationship_rules"].items():
        st.session_state.setdefault(keys[f"rule_{event}"], value)


def _reset_draft(npc_id: str, defaults: dict[str, Any]) -> None:
    keys = _widget_keys(npc_id)
    for field in ("character_name", "character_role", "personality_description", "backstory", "speaking_style", "game_setting"):
        st.session_state[keys[field]] = defaults[field]
    st.session_state[keys["behavioural_boundaries"]] = "\n".join(defaults["behavioural_boundaries"])
    for capability, enabled in defaults["memory_capabilities"].items():
        st.session_state[keys[f"cap_{capability}"]] = enabled
    st.session_state[keys["character_memory_categories"]] = defaults["character_memory_categories"]
    st.session_state[keys["initial_trust_score"]] = defaults["initial_trust_score"]
    st.session_state[keys["relationships_enabled"]] = defaults["relationships_enabled"]
    for event, value in defaults["relationship_rules"].items():
        st.session_state[keys[f"rule_{event}"]] = value
    st.session_state.setdefault("export_drafts", {}).pop(npc_id, None)
    st.session_state.setdefault("export_test_state", {}).pop(npc_id, None)


def _render_temporary_test(npc_id: str, original: dict[str, Any], config: dict[str, Any]) -> None:
    st.caption("This dialogue test uses Groq and isolated temporary session state. It does not touch guest memory or Supabase records.")
    test = st.session_state.setdefault("export_test_state", {}).setdefault(npc_id, {
        "messages": [], "memories": [],
        "relationship": {"trust_score": config["initial_trust_score"], "relationship_status": _relationship_label(config["initial_trust_score"])},
    })
    key = f"export_test_message_{npc_id}"
    with st.form(f"export_test_form_{npc_id}", clear_on_submit=True):
        message = st.text_input("Temporary test message", key=key, max_chars=1000, placeholder="Try an introduction or a fictional promise…")
        submitted = st.form_submit_button("Ask this customized NPC", type="primary")
    if submitted:
        if not message.strip() or len(message) > 1000:
            st.error("Enter a message from 1 to 1,000 characters.")
        else:
            effective = _effective_profile(original, config)
            try:
                prepared = prepare_turn(effective, "Developer", message, test["messages"][-8:], test["memories"], test["relationship"])
                test["messages"].extend([{"role": "user", "content": message.strip()}, {"role": "assistant", "content": prepared.output.reply}])
                allowed = set(memory_types_for(config))
                test["memories"].extend(item for item in prepared.memories if item["memory_type"] in allowed)
                if len(test["memories"]) > 40:
                    test["memories"] = test["memories"][-40:]
                if config["relationships_enabled"] and prepared.relationship_event:
                    event = prepared.relationship_event
                    delta = config["relationship_rules"].get(event.get("event_type"), 0)
                    if delta:
                        score = max(0, min(100, int(test["relationship"]["trust_score"]) + int(delta)))
                        test["relationship"] = {"trust_score": score, "relationship_status": _relationship_label(score)}
                st.session_state.export_test_state[npc_id] = test
            except Exception as exc:
                st.error(f"The temporary test did not complete: {html.escape(str(exc))}")
    if test["messages"]:
        for item in test["messages"][-12:]:
            label = config["character_name"] if item["role"] == "assistant" else "You"
            st.markdown(f"**{html.escape(label)}:** {html.escape(item['content'])}")
        st.caption(f"Temporary test memories: {len(test['memories'])} · trust: {test['relationship']['trust_score']}")
        st.button("Clear temporary dialogue test", key=f"export_test_clear_{npc_id}", on_click=_clear_test, args=(npc_id,))


def _effective_profile(original: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    prompt = build_system_prompt(config)
    profile = dict(original)
    profile.update({
        "name": config["character_name"], "role": config["character_role"],
        "background": config["backstory"], "voice": config["speaking_style"],
        "speaking_style": config["speaking_style"], "system": prompt, "system_prompt": prompt,
    })
    return profile


def _clear_test(npc_id: str) -> None:
    st.session_state.setdefault("export_test_state", {}).pop(npc_id, None)


def _relationship_label(score: int) -> str:
    if score < 20:
        return "Hostile"
    if score < 40:
        return "Distrustful"
    if score < 60:
        return "Neutral"
    if score < 80:
        return "Friendly"
    return "Trusted"


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", value.casefold()).strip("-") or "npc"


def _open_developer() -> None:
    st.session_state.export_access_notice = True
    st.session_state.page = "Player Profile"


def _return_to_world_map() -> None:
    # Choosing to leave cancels only the deferred export destination. Guest play remains intact.
    st.session_state.pop("pending_export_npc", None)
    st.session_state.pop("export_access_notice", None)
    st.session_state.page = "World Map"


def _render_guest_access_restriction() -> None:
    """Render inert, generic preview markup; no character data or export files are built."""
    preview = """<div class="export-gate-preview" aria-hidden="true">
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
    with st.container(key="export-gate-shell"):
        st.markdown(preview, unsafe_allow_html=True)
        with st.container(key="export-gate-overlay"):
            st.markdown("""<div class="export-gate-message">
              <svg class="export-gate-lock" viewBox="0 0 32 32" aria-hidden="true"><rect x="6.5" y="13" width="19" height="15" rx="2"/><path d="M10 13V9a6 6 0 0 1 12 0v4M16 19v4"/></svg>
              <h2>Developer Access Required</h2>
              <p>Unlock the ability to customize, configure and export your own intelligent NPCs. Sign in or create an account to access the Developer Export Studio.</p>
            </div>""", unsafe_allow_html=True)
            with st.container(key="export-gate-actions"):
                left, right = st.columns(2, gap="small")
                with left:
                    st.button("Go to Developer Access", key="export_gate_developer_access", type="primary", on_click=_open_developer, width="stretch")
                with right:
                    st.button("Return to World Map", key="export_gate_return_map", on_click=_return_to_world_map, width="stretch")

