from fastapi.testclient import TestClient

from app.main import app
from app.mock_data import PATIENTS, ladder_step, mock_risk

client = TestClient(app)


def test_weekly_risk_is_sorted_highest_first():
    entries = client.get("/risk/weekly?limit=5").json()
    assert len(entries) == 5
    scores = [e["risk_score"] for e in entries]
    assert scores == sorted(scores, reverse=True)


def test_unknown_patient_is_404():
    assert client.get("/patients/NOPE").status_code == 404


def test_action_can_only_be_decided_once():
    pending = client.get("/actions?status=pending").json()
    action_id = pending[0]["action_id"]

    first = client.post(f"/actions/{action_id}/approve")
    assert first.status_code == 200
    assert first.json()["status"] == "approved"

    # A decided action cannot be changed again.
    assert client.post(f"/actions/{action_id}/reject").status_code == 409


def test_missed_dose_ladder_follows_3_and_7_days():
    p = next(iter(PATIENTS.values()))
    assert ladder_step(p.model_copy(update={"missed_in_a_row": 2})) == "on_track"
    assert ladder_step(p.model_copy(update={"missed_in_a_row": 3})) == "call"
    assert ladder_step(p.model_copy(update={"missed_in_a_row": 7})) == "asha_visit"


def test_isoscreen_without_isoniazid_always_means_high_risk():
    for p in PATIENTS.values():
        entry = mock_risk(p)
        if any(t.result == "inh_not_detected" for t in p.isoscreen_tests):
            assert entry.risk_score >= 0.6
            assert entry.isoscreen_every_days == 14


def test_drug_resistant_patients_get_no_isoscreen_tests():
    # Their regimen has no isoniazid, so the urine strip has nothing to find.
    for p in PATIENTS.values():
        if p.regimen == "drug-resistant":
            assert p.isoscreen_tests == []
            assert mock_risk(p).isoscreen_every_days is None


def test_every_drafted_action_starts_pending_with_a_reason():
    # Read the in-memory store directly: other tests may already have decided some.
    from app.mock_data import _draft_action, _top

    for i, entry in enumerate(_top, start=1):
        action = _draft_action(i, entry)
        assert action.status == "pending"
        assert action.reason


# ---- The XGBoost outcome model (fake trees, so the test doesn't need the real file) ----


def _install_tiny_outcome_model(folder):
    """One tree: more than 4 missed doses -> big push up; else a small push down."""
    import json

    from app.inference.dropout import FEATURES

    features = list(FEATURES)
    missed = features.index("doses_missed_last_4_weeks")
    alcohol = features.index("alcohol_use")
    tree = [
        [missed, 5.0, 1, 2, 0.0],  # split: average answer 0.0 below here
        [alcohol, 1.0, 3, 4, -0.5],  # fewer than 5 missed: split again on alcohol use
        [-1, 0.0, -1, -1, 3.0],  # 5 or more missed
        [-1, 0.0, -1, -1, -0.6],  # no alcohol
        [-1, 0.0, -1, -1, -0.4],  # alcohol: a small push up
    ]
    (folder / "dropout").mkdir(parents=True)
    (folder / "dropout" / "model.json").write_text(
        json.dumps(
            {
                "version": "tiny-outcome",
                "features": features,
                "base_margin": -2.0,
                "top_10_percent_cutoff": 0.2,
                "note": "Test model.",
                "trees": [tree],
            }
        )
    )


def _with_tiny_outcome_model(tmp_path, monkeypatch):
    from app.config import settings
    from app.inference.dropout import get_outcome_model

    _install_tiny_outcome_model(tmp_path)
    monkeypatch.setattr(settings, "model_dir", str(tmp_path))
    get_outcome_model.cache_clear()


def test_outcome_model_scores_and_explains(tmp_path, monkeypatch):
    from app.inference.dropout import get_outcome_model
    from app.mock_data import risk_this_week

    _with_tiny_outcome_model(tmp_path, monkeypatch)
    try:
        p = next(iter(PATIENTS.values())).model_copy(
            update={"doses_missed_last_4_weeks": 8, "missed_in_a_row": 0, "isoscreen_tests": []}
        )
        entry = risk_this_week(p)
        assert entry.model == "tiny-outcome"
        assert entry.is_mock is True  # trained on synthetic patients
        assert entry.risk_score >= 0.6  # margin -2 + 3 = 1 -> 73%, above the 20% cutoff
        assert entry.reasons[0] == "missed 8 of 28 doses"

        steady = p.model_copy(update={"doses_missed_last_4_weeks": 0, "alcohol_use": False})
        assert risk_this_week(steady).risk_score < 0.6
        assert risk_this_week(steady).reasons == []
    finally:
        get_outcome_model.cache_clear()


def test_outcome_model_never_overrides_the_isoscreen_rule(tmp_path, monkeypatch):
    from app.inference.dropout import get_outcome_model
    from app.mock_data import risk_this_week

    _with_tiny_outcome_model(tmp_path, monkeypatch)
    try:
        for p in PATIENTS.values():
            if any(t.result == "inh_not_detected" for t in p.isoscreen_tests):
                calm = p.model_copy(update={"doses_missed_last_4_weeks": 0})
                entry = risk_this_week(calm)
                assert entry.risk_score >= 0.6
                assert entry.reasons[0].startswith("IsoScreen")
    finally:
        get_outcome_model.cache_clear()


def test_without_a_model_file_the_rule_based_stand_in_is_used(tmp_path, monkeypatch):
    from app.config import settings
    from app.inference.dropout import get_outcome_model
    from app.mock_data import risk_this_week

    monkeypatch.setattr(settings, "model_dir", str(tmp_path))
    get_outcome_model.cache_clear()
    try:
        p = next(iter(PATIENTS.values()))
        assert risk_this_week(p) == mock_risk(p)
    finally:
        get_outcome_model.cache_clear()


def test_stretch_puts_the_top_10_percent_cutoff_on_the_high_risk_line():
    from app.inference.dropout import stretch

    assert stretch(0.1, 0.1, 0.6) == 0.6
    assert stretch(0.0, 0.1, 0.6) == 0.0
    assert stretch(1.0, 0.1, 0.6) == 1.0
    assert stretch(0.05, 0.1, 0.6) < stretch(0.2, 0.1, 0.6)
