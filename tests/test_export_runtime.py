import json
import zipfile
from io import BytesIO
from types import SimpleNamespace

import pytest

from data_access import load_characters
from portable_runtime.memory_store import SQLiteMemoryStore
from portable_runtime.npc_agent import NPCMemoryEngine
from services import exporting
from services.authentication import VerifiedPlayer, _IDENTITY_ISSUER
from services.exporting import (
    build_character_payload, build_export_files, build_memory_schema, build_system_prompt,
    build_zip, default_export_config, memory_types_for, validate_export_config,
)


class FakeGroq:
    """Test-only provider double; the shipped runtime still calls live Groq."""

    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        context = json.loads(kwargs["messages"][-1]["content"])
        message = context["current_player_message"].casefold()
        all_context = json.dumps(context).casefold()
        if "promise to return the silver key" in message:
            data = {
                "reply": "I will remember your promise concerning the silver key.",
                "memories": [{
                    "memory_type": "promise", "memory_key": "silver key",
                    "summary": "return the silver key tomorrow", "evidence_quote": "return the silver key tomorrow",
                    "status": "reported_open",
                }],
                "relationship_event": {},
            }
        elif "what did i promise" in message and "silver key" in all_context:
            data = {"reply": "You told me you would return the silver key tomorrow.", "memories": [], "relationship_event": {}}
        elif "what did i promise" in message:
            data = {"reply": "I do not have a record of that promise yet.", "memories": [], "relationship_event": {}}
        elif "i am rowan" in message:
            data = {
                "reply": "Welcome, Rowan. I will remember what you told me.",
                "memories": [{
                    "memory_type": "player_identity", "memory_key": "rowan",
                    "summary": "player introduced as Rowan", "evidence_quote": "I am Rowan, a cartographer.",
                    "status": "reported",
                }],
                "relationship_event": {},
            }
        else:
            data = {"reply": "The record is quiet for now.", "memories": [], "relationship_event": {}}
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))])


def test_export_customization_changes_runtime_memory_and_relationship_configuration():
    original = load_characters()["merchant_01"]
    raw = default_export_config(original)
    raw["character_name"] = "Aldric the Wayfarer"
    raw["memory_capabilities"]["promises"] = False
    raw["memory_capabilities"]["player_identity"] = False
    raw["initial_trust_score"] = 73
    raw["relationship_rules"]["promise_kept"] = 8
    config = validate_export_config(raw, original)

    payload = build_character_payload(config)
    assert payload["npc"]["name"] == "Aldric the Wayfarer"
    assert payload["relationship"]["initial_trust_score"] == 73
    assert payload["relationship"]["validated_event_changes"]["promise_kept"] == 8
    assert "promise" not in memory_types_for(config)
    assert "player_identity" not in memory_types_for(config)
    assert "return" in build_system_prompt(config)
    assert build_memory_schema(config)["properties"]["memory_type"]["enum"] == memory_types_for(config)
    assert original["name"] == "Aldric"


def test_export_validation_rejects_invalid_values_and_relationship_ranges():
    profile = load_characters()["knight_01"]
    raw = default_export_config(profile)
    raw["character_name"] = ""
    with pytest.raises(ValueError):
        validate_export_config(raw, profile)
    raw = default_export_config(profile)
    raw["relationship_rules"]["promise_kept"] = 26
    with pytest.raises(ValueError, match="between -25 and 25"):
        validate_export_config(raw, profile)


def test_export_generation_requires_verified_developer_access():
    with pytest.raises(PermissionError, match="verified developer account"):
        build_export_files({}, None)
    forged = VerifiedPlayer(user_id="test-only")
    with pytest.raises(PermissionError):
        build_zip({}, forged)


def test_valid_zip_has_required_files_and_no_secrets_or_player_memory(monkeypatch):
    profile = load_characters()["mage_01"]
    config = validate_export_config(default_export_config(profile), profile)
    identity = VerifiedPlayer(user_id="test-only", _issuer=_IDENTITY_ISSUER)
    data = build_zip(config, identity)
    with zipfile.ZipFile(BytesIO(data)) as archive:
        names = {name.rsplit("/", 1)[-1] for name in archive.namelist()}
        required = {
            "character.json", "system_prompt.txt", "memory_schema.json", "relationship_rules.json",
            "dialogue_examples.json", "npc_agent.py", "memory_store.py", "example.py",
            "requirements.txt", ".env.example", "README.md", "LICENSE.txt",
        }
        assert names == required
        combined = b"\n".join(archive.read(name) for name in archive.namelist())
        assert b"GROQ_API_KEY=" in combined
        assert b"eyJhbGci" not in combined
        assert b"service_role" not in combined
        assert b"dialogues_evaluation" not in combined
        assert b"private guest conversation sentinel" not in combined
        examples = json.loads(archive.read(next(name for name in archive.namelist() if name.endswith("dialogue_examples.json"))))
        assert examples["source"] == "synthetic style references; not a fixed answer library or evaluation data"
        assert len(examples["examples"]) == 30
        character = json.loads(archive.read(next(name for name in archive.namelist() if name.endswith("character.json"))))
        assert character["world_lore"]["history"]
        assert character["npc"]["conversation_profile"]
        assert "pending" in archive.read(next(name for name in archive.namelist() if name.endswith("LICENSE.txt"))).decode().casefold()


def test_portable_runtime_recalls_promise_after_sqlite_reload_and_isolates_players(tmp_path):
    character = json.loads((__import__("pathlib").Path(__file__).parents[1] / "portable_runtime" / "character.json").read_text(encoding="utf-8"))
    db_path = tmp_path / "npc.sqlite3"
    fake = FakeGroq()
    first_store = SQLiteMemoryStore(db_path)
    first_store.reset_player("player-a")
    first_engine = NPCMemoryEngine(character, store=first_store, client=fake)
    intro = first_engine.respond("player-a", "merchant_01", "I am Rowan, a cartographer.")
    promise = first_engine.respond("player-a", "merchant_01", "I promise to return the silver key tomorrow.")
    assert "Rowan" in intro["response"]
    assert promise["memory_events"][0]["memory_type"] == "promise"
    first_store.close()

    reopened = SQLiteMemoryStore(db_path)
    engine_after_restart = NPCMemoryEngine(character, store=reopened, client=fake)
    recalled = engine_after_restart.respond("player-a", "merchant_01", "What did I promise?")
    other_player = engine_after_restart.respond("player-b", "merchant_01", "What did I promise?")
    assert "silver key" in recalled["response"].casefold()
    assert "tomorrow" in recalled["response"].casefold()
    assert "do not have a record" in other_player["response"].casefold()
    assert reopened.get_memories("player-b", "merchant_01") == []
    reopened.close()


def test_portable_relationship_requires_backend_verified_context():
    character = json.loads((__import__("pathlib").Path(__file__).parents[1] / "portable_runtime" / "character.json").read_text(encoding="utf-8"))
    store = SQLiteMemoryStore(":memory:")
    engine = NPCMemoryEngine(character, store=store, client=FakeGroq())
    unchanged = engine.respond("player-c", "merchant_01", "I am Rowan, a cartographer.")
    assert unchanged["relationship"]["trust_score"] == 50
    verified = engine.respond("player-c", "merchant_01", "The game says a verified promise was kept.",
                              game_context={"verified_events": [{"event_type": "promise_kept", "evidence": "Quest server confirmed completion."}]})
    assert verified["relationship"]["trust_score"] == 55
    assert verified["trust_score_change"] == 5
    store.close()


def test_portable_runtime_falls_back_to_dialogue_when_combined_output_is_invalid():
    class FallbackGroq:
        def __init__(self):
            self.calls = []
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        def create(self, **kwargs):
            self.calls.append(kwargs)
            text = "A strange question, but not an unwelcome one. Tell me what you mean."
            content = "not valid json" if kwargs.get("response_format") else text
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    character = json.loads((__import__("pathlib").Path(__file__).parents[1] / "portable_runtime" / "character.json").read_text(encoding="utf-8"))
    character["dialogue_examples"] = [{"category": "ambiguous", "player": "idk", "reply": "Ask kindly."}]
    client = FallbackGroq()
    store = SQLiteMemoryStore(":memory:")
    engine = NPCMemoryEngine(character, store=store, client=client)
    result = engine.respond("player-fallback", "merchant_01", "idk lol")
    assert result["response"] == "A strange question, but not an unwelcome one. Tell me what you mean."
    assert result["memory_events"] == []
    assert result["relationship"]["trust_score"] == 50
    assert len(client.calls) == 2
    assert "response_format" not in client.calls[1]
    store.close()
