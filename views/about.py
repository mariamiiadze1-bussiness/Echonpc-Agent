from __future__ import annotations

import streamlit as st


def render_about() -> None:
    st.markdown("<div class='eyebrow'>WHY THIS WORLD EXISTS</div><h1 class='page-title'>A story should remember who lived it.</h1><p class='page-lede'>EchoNPC explores a more continuous kind of game conversation: characters whose responses can reflect what a player has said and done before.</p>", unsafe_allow_html=True)
    left, right = st.columns([1.25, 1])
    with left:
        st.markdown("""
        <article class="prose-card"><h2>The problem</h2>
        <p>Many game conversations feel repetitive when characters cannot carry meaningful context from one encounter to the next. Promises, choices and relationships can seem to reset.</p>
        <h2>The proposed direction</h2>
        <p>EchoNPC is a university project testing a dialogue agent that retrieves one player’s sourced memories for one character at a time. A memory keeps its source and confidence; player reports are not treated as verified events.</p>
        <h2>Academic transparency</h2>
        <p>Reference and held-out dialogue scenarios are fictional synthetic examples; they are not real player histories or model training data. The research survey is separate from this application, and survey participant information is not imported.</p>
        <h2>Privacy</h2><p>Supabase Auth verifies accounts. Alias, conversations, sourced memories and game relationship values are stored in the configured Supabase project. Current conversation text and the retrieved context needed for a reply are sent to Groq. If a player chooses NPC voice playback, the cleaned NPC reply text is sent to ElevenLabs to synthesize audio; prompts, account emails and memory records are not sent directly to ElevenLabs, although the reply may reflect prior conversation context. The account email is not sent to Groq. There is no automatic expiry configured; use Settings to erase stored game data. Do not enter real-world secrets or sensitive personal information.</p></article>
        """, unsafe_allow_html=True)
    with right:
        architecture = ["<div class='architecture-card'><div class='eyebrow'>MEMORY-AWARE AGENT</div><h3>One player's story, one character at a time</h3>"]
        steps = [("01", "Player input"), ("02", "AI dialogue agent"), ("03", "Memory retrieval"), ("04", "Context-aware response"), ("05", "Memory update")]
        for number, label in steps:
            architecture.append(f"<div class='architecture-step'><span>{number}</span><strong>{label}</strong><small>Server-side</small></div>")
        architecture.append("</div>")
        st.markdown("".join(architecture), unsafe_allow_html=True)
    st.markdown("<div class='assumption-note'><strong>Research context</strong> · Eight university-group-chat respondents completed the separate survey. This small convenience sample supports prototype testing but does not establish broad market demand or validate the map, journal or visual design. Relationship scores are fictional game mechanics.</div>", unsafe_allow_html=True)
