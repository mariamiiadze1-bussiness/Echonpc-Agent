import json

import pytest

from agent.orchestrator import process_turn
from data_access import load_characters
from services.guest_memory import GuestLimitError, GuestMemoryStore
from services.store_factory import select_memory_store


def test_guest_mode_selects_session_store_without_supabase(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("Guest mode must not create a Supabase client.")

    monkeypatch.setattr("services.database.create_client", fail_if_called)
    session = {"guest_session": {"guest_id": "guest-one", "player_alias": "Rowan"}}

    store = select_memory_store(None, session)

    assert isinstance(store, GuestMemoryStore)
    assert store.guest_id == "guest-one"
    assert store.alias == "Rowan"


def test_guest_memory_survives_store_recreation_and_is_npc_scoped():
    session = {}
    store = GuestMemoryStore(session, alias="Rowan")
    merchant = store.create_conversation("merchant_01")
    knight = store.create_conversation("knight_01")
    store.insert_player_message(merchant["conversation_id"], "merchant_01", "turn-a", "I promise to return the silver key tomorrow.")
    store.insert_player_message(knight["conversation_id"], "knight_01", "turn-b", "I will guard the bridge.")
    memory = store.save_memory("merchant_01", {
        "memory_type": "promise", "memory_key": "silver key", "status": "reported_open",
        "importance": .8, "confidence": .5,
        "content": {"summary": "return the silver key tomorrow", "evidence_quote": "return the silver key tomorrow"},
    })
    store.update_relationship("knight_01", 58)

    after_rerun = GuestMemoryStore(session)
    assert after_rerun.guest_id == store.guest_id
    assert after_rerun.alias == "Rowan"
    assert after_rerun.conversation_messages(merchant["conversation_id"], "merchant_01")[0]["content"].startswith("I promise")
    assert after_rerun.get_memories("merchant_01")[0]["memory_id"] == memory["memory_id"]
    assert after_rerun.get_memories("knight_01") == []
    assert after_rerun.get_relationship("knight_01")["trust_score"] == 58
    assert after_rerun.get_relationship("merchant_01")["trust_score"] == 50


def test_guest_sessions_are_isolated():
    first_state, second_state = {}, {}
    first = GuestMemoryStore(first_state, alias="First")
    second = GuestMemoryStore(second_state, alias="Second")
    conv = first.create_conversation("merchant_01")
    first.insert_player_message(conv["conversation_id"], "merchant_01", "turn-1", "My name is Rowan.")
    first.save_memory("merchant_01", {"memory_type": "player_identity", "memory_key": "rowan", "content": {"summary": "Rowan", "evidence_quote": "My name is Rowan."}})

    assert first.guest_id != second.guest_id
    assert second.list_memories() == []
    assert second.list_conversations() == []
    with pytest.raises(PermissionError):
        second.conversation_messages(conv["conversation_id"], "merchant_01")


def test_guest_relationship_updates_are_clamped_and_journal_ready():
    store = GuestMemoryStore({})
    assert store.get_relationship("mage_01")["trust_score"] == 50
    record = store.update_relationship("mage_01", 103, {
        "event_type": "test_event", "previous_trust_score": 50, "trust_change": 50,
        "supporting_evidence": "bounded test",
    })
    assert record["trust_score"] == 100
    assert record["relationship_status"] == "Trusted"
    assert store.all_relationships()
    assert store.list_relationship_events("mage_01")[0]["supporting_evidence"] == "bounded test"


def test_guest_reset_clears_all_temporary_state_but_keeps_session_identity():
    state = {}
    store = GuestMemoryStore(state, alias="Mira")
    conversation = store.create_conversation("mage_01")
    store.insert_player_message(conversation["conversation_id"], "mage_01", "turn-1", "I found an ancient map.")
    guest_id = store.guest_id

    store.reset_memory()

    reset = GuestMemoryStore(state)
    assert reset.guest_id == guest_id
    assert reset.alias == "Mira"
    assert reset.list_memories() == []
    assert reset.list_conversations() == []
    assert reset.usage_counters()["turns"] == 0


def test_exit_guest_clears_guest_and_pending_export_state(monkeypatch):
    from components import navigation

    class Session(dict):
        __getattr__ = dict.__getitem__
        __setattr__ = dict.__setitem__

    state = Session({
        "guest_session": {"guest_id": "guest-one"},
        "player": {"guest_id": "guest-one", "alias": "Rowan"},
        "pending_export_npc": "merchant_01",
        "export_drafts": {"merchant_01": {"character_name": "Custom"}},
        "export_test_state": {"merchant_01": {"messages": ["temporary"]}},
        "auth_tokens": None,
    })
    monkeypatch.setattr(navigation.st, "session_state", state)

    navigation._exit_guest()

    assert state["page"] == "Opening"
    for key in ("guest_session", "player", "pending_export_npc", "export_drafts", "export_test_state"):
        assert key not in state


def test_guest_usage_limit_blocks_excess_turns():
    store = GuestMemoryStore({})
    store._session["usage"]["turns"] = 20
    conversation = store.create_conversation("merchant_01")
    with pytest.raises(GuestLimitError):
        store.insert_player_message(conversation["conversation_id"], "merchant_01", "turn-limit", "One more message.")


def test_shared_agent_engine_saves_guest_turn_and_memory_without_supabase(monkeypatch):
    message = "I promise to return the silver key tomorrow."
    model_output = {
        "reply": "A promise entered in ink, then. I shall expect the silver key tomorrow.",
        "memories": [{
            "memory_type": "promise", "memory_key": "silver key", "summary": "return the silver key tomorrow",
            "evidence_quote": "return the silver key tomorrow", "proposed_status": "open", "importance": .8, "confidence": .7,
        }],
        "relationship_event": {"event_type": "none", "evidence_kind": "none", "evidence_quote": ""},
    }
    monkeypatch.setattr("agent.orchestrator.generate_structured_turn", lambda messages: json.dumps(model_output))
    store = GuestMemoryStore({})
    first = store.create_conversation("merchant_01")
    result = process_turn(store, load_characters()["merchant_01"], first["conversation_id"], "merchant_01",
                          "turn-promise", "Rowan", message)
    assert result.assistant_message["content"].startswith("A promise")
    assert store.list_memories("merchant_01")[0]["memory_type"] == "promise"

    fresh_conversation = store.create_conversation("merchant_01")
    assert store.relevant_memories("merchant_01", "What did I promise about the silver key?", limit=2)
    assert store.conversation_messages(first["conversation_id"], "merchant_01")[-1]["role"] == "assistant"
    assert store.conversation_messages(fresh_conversation["conversation_id"], "merchant_01") == []
