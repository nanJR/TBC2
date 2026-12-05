"""The TBC² agent (app/agent/graph.py): it drafts, and only a person decides."""

from fastapi.testclient import TestClient

from app import mock_data
from app.agent import graph
from app.main import app
from app.schemas import Action

client = TestClient(app)
DISTRICT = "Chamarajanagar"


def run():
    return client.post("/actions/draft", params={"district": DISTRICT})


def test_every_draft_is_pending_with_a_reason():
    before = set(mock_data.ACTIONS)
    body = run().json()
    assert 0 < len(body["drafted"]) <= graph.MAX_DRAFTS_PER_RUN
    for action in body["drafted"]:
        assert action["status"] == "pending" and action["reason"]
        assert mock_data.PATIENTS[action["patient_id"]].district == DISTRICT
    # Saved for review, and nothing that existed before was changed.
    assert set(mock_data.ACTIONS) - before == {a["action_id"] for a in body["drafted"]}


def test_no_second_draft_for_a_patient_who_is_already_waiting():
    first = {a["patient_id"] for a in run().json()["drafted"]}
    second = run().json()
    assert first.isdisjoint(a["patient_id"] for a in second["drafted"])
    waiting = {s["patient_id"] for s in second["skipped"] if s["why"] == "already waiting"}
    assert first <= waiting


def test_the_agent_never_approves_anything():
    approved_before = [a.action_id for a in mock_data.ACTIONS.values() if a.status != "pending"]
    run()
    approved_after = [a.action_id for a in mock_data.ACTIONS.values() if a.status != "pending"]
    assert approved_after == approved_before


def test_guard_drops_unsafe_or_duplicate_drafts():
    def action(i, patient, draft="Namaskara!", reason="missed 3 doses", status="pending"):
        return Action(
            action_id=i, patient_id=patient, type="call", reason=reason, draft=draft, status=status
        )

    state = {
        "skipped": [],
        "drafts": [
            action(1, "SYN-1"),
            action(2, "SYN-1"),  # duplicate
            action(3, "SYN-2", draft="You have TB, come in."),  # diagnoses
            action(4, "SYN-3", reason=" "),  # no reason
            action(5, "SYN-4", status="approved"),  # agent may not approve
        ],
    }
    result = graph.guard(state)
    assert [a.action_id for a in result["kept"]] == [1]
    assert len(result["skipped"]) == 4


def test_unknown_district_is_refused():
    assert client.post("/actions/draft", params={"district": "Atlantis"}).status_code == 404
