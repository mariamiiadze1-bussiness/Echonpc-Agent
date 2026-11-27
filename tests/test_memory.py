from agent.memory_extractor import approved_memory_payloads
from agent.schemas import NPCTurn, ProposedStatus


def make_turn():
    return NPCTurn.model_validate({
        "reply": "I will remember.",
        "memories": [
            {"memory_type": "promise", "memory_key": "return sword", "summary": "Returned sword",
             "evidence_quote": "I will return the sword tomorrow", "proposed_status": "open",
             "importance": 0.8, "confidence": 1.0},
            {"memory_type": "promise", "memory_key": "return sword", "summary": "Same promise",
             "evidence_quote": "I will return the sword tomorrow", "proposed_status": "open",
             "importance": 0.7, "confidence": 0.7},
        ],
        "relationship_event": {"event_type": "none", "evidence_kind": "none", "evidence_quote": ""},
    })


def test_memories_are_deduplicated_capped_and_status_stays_reported():
    records = approved_memory_payloads(make_turn(), "I will return the sword tomorrow")
    assert len(records) == 1
    assert records[0]["status"] == "reported_open"
    assert records[0]["confidence"] == 0.65
    assert records[0]["content"]["summary"] == "I will return the sword tomorrow"
    assert records[0]["content"]["source_kind"] == "player_report"


def test_unverifiable_completed_claim_is_only_reported():
    turn = make_turn()
    changed = turn.model_copy(update={"memories": [turn.memories[0].model_copy(update={
        "proposed_status": ProposedStatus.FULFILLED, "evidence_quote": "I promised to return the sword",
    })]})
    record = approved_memory_payloads(changed, "I promised to return the sword")[0]
    assert record["status"] == "reported"
