"""Session-persistent NPC voice preferences, independent of Streamlit widgets."""
from __future__ import annotations

from typing import MutableMapping, Any

ENABLED_KEY = "npc_voices_enabled"
AUTO_PLAY_KEY = "npc_voice_auto_play"
ENABLED_WIDGET_KEY = "settings_npc_voices_enabled_widget"
AUTO_PLAY_WIDGET_KEY = "settings_npc_voice_auto_play_widget"


def initialize_voice_preferences(state: MutableMapping[str, Any]) -> None:
    """Initialize durable preferences once; never overwrite a player's choice."""
    state.setdefault(ENABLED_KEY, False)
    state.setdefault(AUTO_PLAY_KEY, False)


def save_voice_enabled_preference(state: MutableMapping[str, Any]) -> None:
    state[ENABLED_KEY] = bool(state.get(ENABLED_WIDGET_KEY, False))


def save_auto_play_preference(state: MutableMapping[str, Any]) -> None:
    state[AUTO_PLAY_KEY] = bool(state.get(AUTO_PLAY_WIDGET_KEY, False))


def prepare_voice_preference_widgets(state: MutableMapping[str, Any]) -> None:
    """Restore ephemeral widget values from durable preferences after navigation."""
    initialize_voice_preferences(state)
    state.setdefault(ENABLED_WIDGET_KEY, bool(state[ENABLED_KEY]))
    state.setdefault(AUTO_PLAY_WIDGET_KEY, bool(state[AUTO_PLAY_KEY]))
