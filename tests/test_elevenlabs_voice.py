from __future__ import annotations

import json

import pytest

from services import elevenlabs_voice as voice


def _configured(monkeypatch, *, duplicate: bool = False):
    values = {
        "ELEVENLABS_API_KEY": "test-secret-key",
        "ALDRIC_VOICE_ID": "voice-aldric",
        "VALEN_VOICE_ID": "voice-valen",
        "LYRA_VOICE_ID": "voice-lyra",
    }
    if duplicate:
        values["LYRA_VOICE_ID"] = values["ALDRIC_VOICE_ID"]
    monkeypatch.setattr(voice, "setting", lambda key: values.get(key, ""))
    return values


def test_distinct_voice_mapping_for_each_npc(monkeypatch):
    values = _configured(monkeypatch)
    assert voice._voice_configuration("merchant_01") == (values["ELEVENLABS_API_KEY"], values["ALDRIC_VOICE_ID"])
    assert voice._voice_configuration("knight_01") == (values["ELEVENLABS_API_KEY"], values["VALEN_VOICE_ID"])
    assert voice._voice_configuration("mage_01") == (values["ELEVENLABS_API_KEY"], values["LYRA_VOICE_ID"])


def test_missing_credentials_fail_safely(monkeypatch):
    monkeypatch.setattr(voice, "setting", lambda _key: "")
    with pytest.raises(voice.VoiceUnavailable):
        voice.synthesize_npc_speech("merchant_01", "Good evening.", "Aldric")


def test_duplicate_voice_ids_are_rejected(monkeypatch):
    _configured(monkeypatch, duplicate=True)
    with pytest.raises(voice.VoiceUnavailable):
        voice._voice_configuration("merchant_01")


def test_dialogue_cleaner_removes_markdown_and_metadata():
    actual = voice.clean_dialogue_for_speech(
        "**Aldric:** Good evening, traveler. [low voice] *The road is wet.*\n\nMemory: never speak this line.\n[Open the ledger](https://example.invalid)",
        "Aldric",
    )
    assert actual == "Good evening, traveler. The road is wet. Open the ledger"


def test_request_sends_only_clean_reply_with_flash_model(monkeypatch):
    values = _configured(monkeypatch)
    captured = {}

    class Response:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, size):
            captured["read_limit"] = size
            return b"fake mp3 audio"

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(voice, "urlopen", fake_urlopen)
    result = voice.synthesize_npc_speech("knight_01", "**Hold the line.**", "Sir Valen")
    request = captured["request"]
    body = json.loads(request.data)
    assert result == b"fake mp3 audio"
    assert "voice-valen" in request.full_url
    assert request.get_header("Xi-api-key") == values["ELEVENLABS_API_KEY"]
    assert body["text"] == "Hold the line."
    assert body["model_id"] == "eleven_flash_v2_5"
    assert "memories" not in body and "prompt" not in body
    assert captured["timeout"] == 25
    assert captured["read_limit"] == voice.MAX_AUDIO_BYTES + 1


def test_http_failure_is_safely_reported(monkeypatch):
    _configured(monkeypatch)
    def failed(*_args, **_kwargs):
        raise OSError("provider error with sensitive details")
    monkeypatch.setattr(voice, "urlopen", failed)
    with pytest.raises(voice.VoiceUnavailable):
        voice.synthesize_npc_speech("mage_01", "The stars remember.", "Lyra")


class _State(dict):
    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc
    def __setattr__(self, key, value):
        self[key] = value


class _FakeStreamlit:
    def __init__(self, state, clicked=True):
        self.session_state = state
        self.clicked = clicked
    def button(self, *_args, **_kwargs):
        return self.clicked


def test_missing_voice_credentials_do_not_interrupt_dialogue(monkeypatch):
    from views import interaction_room
    state = _State(npc_voices_enabled=True, npc_voice_auto_play=False)
    monkeypatch.setattr(interaction_room, "st", _FakeStreamlit(state))
    monkeypatch.setattr(interaction_room, "synthesize_npc_speech",
                        lambda *_args: (_ for _ in ()).throw(voice.VoiceUnavailable()))
    result = interaction_room._render_voice_control(
        "merchant_01", "Aldric", {"turn_id": "turn-1", "content": "Good evening."}, auto_play=False,
    )
    assert result == "unavailable"
    assert state["npc_voice_generation_count"] == 1


def test_replay_reuses_session_audio_without_another_api_request(monkeypatch):
    from views import interaction_room
    state = _State(npc_voices_enabled=True, npc_voice_auto_play=False)
    monkeypatch.setattr(interaction_room, "st", _FakeStreamlit(state))
    calls = []
    monkeypatch.setattr(interaction_room, "synthesize_npc_speech",
                        lambda *_args: calls.append(1) or b"cached mp3")
    monkeypatch.setattr(interaction_room, "_render_compact_audio", lambda _audio: None)
    message = {"turn_id": "turn-2", "content": "The road is quiet."}
    assert interaction_room._render_voice_control("merchant_01", "Aldric", message, auto_play=False) == "played"
    assert interaction_room._render_voice_control("merchant_01", "Aldric", message, auto_play=False) == "played"
    assert len(calls) == 1
    assert state["npc_voice_audio_cache"]


def test_session_usage_cap_blocks_additional_generation(monkeypatch):
    from views import interaction_room
    state = _State(npc_voices_enabled=True, npc_voice_auto_play=False, npc_voice_generation_count=20)
    monkeypatch.setattr(interaction_room, "st", _FakeStreamlit(state))
    monkeypatch.setattr(interaction_room, "synthesize_npc_speech",
                        lambda *_args: pytest.fail("usage limit should block API call"))
    result = interaction_room._render_voice_control(
        "mage_01", "Lyra", {"turn_id": "turn-3", "content": "The stars remember."}, auto_play=False,
    )
    assert result == "unavailable"
