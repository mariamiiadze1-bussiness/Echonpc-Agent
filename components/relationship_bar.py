from __future__ import annotations

import streamlit as st


def level_for(score: int, levels: list[dict]) -> str:
    for level in levels:
        if level["min"] <= score <= level["max"]:
            return level["label"]
    return "Unknown"


def render_relationship(rules: dict, score: int = 50, *, illustrative: bool = True) -> None:
    level = level_for(score, rules["scale"]["levels"])
    st.markdown(f"<div class='relationship-head'><span>Relationship</span><strong>{level}</strong></div>", unsafe_allow_html=True)
    st.progress(score / 100)
    st.caption(f"{score} / 100 · {level}")
    st.caption("Illustrative neutral baseline from the proposed rules; not a retrieved player score." if illustrative else "Stored fictional game relationship; not a psychological measurement.")
