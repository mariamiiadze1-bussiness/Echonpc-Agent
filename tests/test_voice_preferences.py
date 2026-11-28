from __future__ import annotations

from services.voice_preferences import (
    AUTO_PLAY_KEY,
    AUTO_PLAY_WIDGET_KEY,
    ENABLED_KEY,
    ENABLED_WIDGET_KEY,
    initialize_voice_preferences,
    prepare_voice_preference_widgets,
    save_auto_play_preference,
    save_voice_enabled_preference,
)


def test_preferences_initialize_once_without_overwriting_player_choice():
    state = {ENABLED_KEY: True, AUTO_PLAY_KEY: True}
    initialize_voice_preferences(state)
    assert state[ENABLED_KEY] is True
    assert state[AUTO_PLAY_KEY] is True


def test_widget_callbacks_sync_to_separate_durable_keys():
    state = {ENABLED_WIDGET_KEY: True, AUTO_PLAY_WIDGET_KEY: True}
    save_voice_enabled_preference(state)
    save_auto_play_preference(state)
    assert state[ENABLED_KEY] is True
    assert state[AUTO_PLAY_KEY] is True
    assert ENABLED_KEY != ENABLED_WIDGET_KEY
    assert AUTO_PLAY_KEY != AUTO_PLAY_WIDGET_KEY


def test_preferences_restore_after_streamlit_cleans_up_page_widgets():
    state = {ENABLED_KEY: True, AUTO_PLAY_KEY: True}
    # Leaving Settings makes Streamlit remove widget-owned keys.
    state.pop(ENABLED_WIDGET_KEY, None)
    state.pop(AUTO_PLAY_WIDGET_KEY, None)
    prepare_voice_preference_widgets(state)
    assert state[ENABLED_WIDGET_KEY] is True
    assert state[AUTO_PLAY_WIDGET_KEY] is True
    assert state[ENABLED_KEY] is True
    assert state[AUTO_PLAY_KEY] is True


def test_room_auto_play_uses_persistent_preferences_and_generates_audio(monkeypatch):
    from views import interaction_room

    class State(dict):
        def __getattr__(self, key):
            return self.get(key)
        def __setattr__(self, key, value):
            self[key] = value

    class FakeStreamlit:
        def __init__(self, state):
            self.session_state = state
        def button(self, *_args, **_kwargs):
            return False

    state = State(npc_voices_enabled=True, npc_voice_auto_play=True)
    monkeypatch.setattr(interaction_room, "st", FakeStreamlit(state))
    generated = []
    monkeypatch.setattr(interaction_room, "synthesize_npc_speech", lambda *args: generated.append(args) or b"audio")
    monkeypatch.setattr(interaction_room, "_render_compact_audio", lambda _audio: None)
    result = interaction_room._render_voice_control(
        "merchant_01", "Aldric", {"turn_id": "new-turn", "content": "The road remembers."}, auto_play=True,
    )
    assert result == "played"
    assert len(generated) == 1
    assert state["npc_voice_auto_attempted"]
